"""Zaman sıralı doğrulama ve ürün başına model seçimi."""

from collections.abc import Callable
from concurrent.futures import Executor
from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import numpy.typing as npt

from app.ml_engine.models import global_model
from app.ml_engine.models.statistical import forecast_products
from app.ml_engine.panel import HORIZON, Array, Panel

MODELS = ("baseline", "ets", "croston", "lightgbm", "hybrid")
FOLD_OFFSETS = (30, 60, 90)
MIN_TRAINING_DAYS = 28


@dataclass(frozen=True)
class Metrics:
    """Ürün başına hata ölçüleri; hesaplanamayan değer NaN olur."""

    rmse: Array
    wape: Array  # toplam mutlak hata / toplam satış
    mape: Array  # yalnızca satış olan günler


@dataclass(frozen=True)
class Selection:
    model: npt.NDArray[np.int64]  # MODELS sırası; doğrulanamayan üründe -1
    rmse: Array


def _ratio(numerator: Array, denominator: Array) -> Array:
    empty = np.full(numerator.shape, np.nan)
    return np.asarray(np.divide(numerator, denominator, out=empty, where=denominator > 0))


def measure(actual: Array, predicted: Array) -> Metrics:
    """[ürün, gün] tablolarını karşılaştırır; NaN günler atlanır."""
    error = np.abs(actual - predicted)
    valid = ~np.isnan(error)
    count = valid.sum(axis=1).astype(float)
    sales = np.where(valid, actual, 0.0)
    relative = np.divide(error, actual, out=np.zeros_like(error), where=valid & (actual > 0))
    return Metrics(
        rmse=np.sqrt(_ratio(np.nansum(error**2, axis=1), count)),
        wape=_ratio(np.nansum(error, axis=1), sales.sum(axis=1)),
        mape=_ratio(relative.sum(axis=1), (sales > 0).sum(axis=1).astype(float)),
    )


def monthly_accuracy(actual: Array, predicted: Array) -> Array:
    """30 günlük toplamların isabeti (0-1): 1 - toplam hata / toplam satış.

    Gün gün sapma birbirini götürür; sipariş kararı için önemli olan aylık toplamdır.
    """
    shape = (len(actual), -1, 30)
    sales, expected = (table.reshape(shape).sum(axis=2) for table in (actual, predicted))
    error = np.abs(sales - expected)  # ölçülmeyen ay NaN kalır
    return np.maximum(0.0, 1 - _ratio(np.nansum(error, axis=1), np.nansum(sales, axis=1)))


def forecast_all(panel: Panel, executor: Executor) -> tuple[Array, lgb.Booster | None]:
    """Panelin sonrasını tüm modellerle tahmin eder: [model, ürün, gün]."""
    first_day = panel.first_day
    histories = [panel.clean[row, first_day[row] :] for row in range(len(panel.product_ids))]
    booster = global_model.train(panel)
    results = forecast_products(histories, executor)
    results["lightgbm"] = (
        global_model.predict(booster, panel)
        if booster
        else np.full((len(histories), HORIZON), np.nan)
    )
    results["hybrid"] = (results["ets"] + results["lightgbm"]) / 2
    return np.stack([results[name] for name in MODELS]), booster


def select_models(
    panel: Panel, executor: Executor, on_fold: Callable[[], None] = lambda: None
) -> Selection:
    """Her ürün için geçmiş denemelerde RMSE'si en düşük modeli seçer."""
    products = len(panel.product_ids)
    squared = np.zeros((len(MODELS), products))
    days = np.zeros(products)
    for offset in FOLD_OFFSETS:
        origin = panel.days - offset
        rows = np.flatnonzero(panel.first_day <= origin - MIN_TRAINING_DAYS)
        if origin <= 0 or not len(rows):
            on_fold()
            continue
        past = panel.until(origin)
        position = {name: index for index, name in enumerate(past.product_ids)}
        columns = [position[panel.product_ids[row]] for row in rows]
        predicted = forecast_all(past, executor)[0][:, columns, :offset]
        actual = panel.actual[rows, origin:]
        # Bir denemede uygulanamayan model NaN olur ve o ürün için elenir.
        squared[:, rows] += np.sum((predicted - actual) ** 2, axis=2)
        days[rows] += offset
        on_fold()
    rmse = np.sqrt(np.divide(squared, days, out=np.full_like(squared, np.nan), where=days > 0))
    tested = days > 0
    best = np.where(tested, np.argmin(np.nan_to_num(rmse, nan=np.inf), axis=0), -1)
    return Selection(model=best, rmse=rmse[best, np.arange(products)])


def pick(forecasts: Array, selection: Selection) -> Array:
    """Seçilen modelin tahmini; model son veriye uygulanamadıysa temel ölçü."""
    rows = np.arange(forecasts.shape[1])
    chosen = forecasts[np.maximum(selection.model, 0), rows]
    unusable = np.isnan(chosen).any(axis=1)
    chosen[unusable] = forecasts[0, unusable]
    return chosen
