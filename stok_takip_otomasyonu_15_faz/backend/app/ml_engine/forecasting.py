"""Bir firmanın tüm ürünleri için tahmin üretir.

İşlemciyi uzun süre kullanır; API içinde çağrılmaz.
"""

import os
from collections.abc import Callable
from concurrent.futures import Executor, ProcessPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import polars as pl

from app.ml_engine.cold_start import MIN_HISTORY_DAYS
from app.ml_engine.dataset import SalesData
from app.ml_engine.evaluation import (
    FOLD_OFFSETS,
    MIN_TRAINING_DAYS,
    MODELS,
    Metrics,
    Selection,
    forecast_all,
    measure,
    monthly_accuracy,
    pick,
    select_models,
)
from app.ml_engine.intervals import SPANS, Limits, Spread, bounds, learn_limits
from app.ml_engine.models import global_model
from app.ml_engine.panel import HORIZON, Array, Panel, build_panel
from app.ml_engine.pipeline import prepare

TOTAL_SPANS = SPANS[1:]
_RECENT_DAYS = 90
# Gizli dönem ve asıl tahmin: her birinde model seçimi denemeleri ve bir son tahmin
_ROUND = len(FOLD_OFFSETS) + 1
_UNITS = 2 * _ROUND


@dataclass(frozen=True)
class Interval:
    lower: Array
    expected: Array
    upper: Array


@dataclass(frozen=True)
class ProductForecast:
    product_id: str
    method: str
    low_confidence: bool
    daily: Interval  # HORIZON gün
    totals: dict[int, tuple[float, float, float]]  # süre -> alt, beklenen, üst
    rmse: float | None
    wape: float | None
    mape: float | None
    accuracy_30: float | None  # 30 günlük toplamların isabeti


@dataclass(frozen=True)
class ForecastResult:
    start: date  # tahminin ilk günü: son satış gününün ertesi
    products: list[ProductForecast]
    artifact: bytes | None  # eğitilmiş LightGBM modeli


class _Steps:
    """Biten model eğitimlerini sayar; ilerleme süre tahminine değil, bu sayıya dayanır."""

    def __init__(self, on_progress: Callable[[float], None]) -> None:
        self._done = 0
        self._on_progress = on_progress

    def advance(self) -> None:
        self.reach(self._done + 1)

    def reach(self, done: int) -> None:
        self._done = done
        self._on_progress(done / _UNITS)


@dataclass(frozen=True)
class _Holdout:
    metrics: Metrics
    accuracy: Array
    limits: Limits


def _recent_mean(panel: Panel) -> Array:
    return np.asarray(np.nanmean(panel.clean[:, -_RECENT_DAYS:], axis=1))


def _run_holdout(panel: Panel, executor: Executor, steps: _Steps) -> _Holdout:
    """Tüm yöntemi son dönemi gizleyerek çalıştırır; hata ve aralık genişliği buradan gelir."""
    products = len(panel.product_ids)
    actual, predicted = (np.full((products, HORIZON), np.nan) for _ in range(2))
    spread = Spread(np.zeros(products), np.zeros(products))
    length = next((n for n in (HORIZON, 30) if panel.days >= 2 * n + MIN_TRAINING_DAYS + 30), 0)
    origin = panel.days - length
    rows = np.flatnonzero(panel.first_day <= origin - MIN_HISTORY_DAYS)
    if length and len(rows):
        past = panel.until(origin)
        position = {name: index for index, name in enumerate(past.product_ids)}
        columns = [position[panel.product_ids[row]] for row in rows]
        selection = select_models(past, executor, steps.advance)
        chosen = pick(forecast_all(past, executor)[0], selection)
        predicted[rows, :length] = chosen[columns, :length]
        actual[rows, :length] = panel.actual[rows, origin:]
        spread.rmse[rows] = selection.rmse[columns]
        spread.mean[rows] = _recent_mean(past)[columns]
    steps.reach(_ROUND)
    return _Holdout(
        metrics=measure(actual, predicted),
        accuracy=monthly_accuracy(actual, predicted),
        limits=learn_limits(actual, predicted, spread),
    )


def _forecast_established(
    panel: Panel, executor: Executor, steps: _Steps
) -> tuple[list[ProductForecast], bytes | None]:
    holdout = _run_holdout(panel, executor, steps)
    selection: Selection = select_models(panel, executor, steps.advance)
    forecasts, booster = forecast_all(panel, executor)
    steps.advance()
    expected = pick(forecasts, selection)
    spread = Spread(selection.rmse, _recent_mean(panel))
    lower, upper = bounds(expected, spread, holdout.limits, 1)
    totals = {}
    for span in TOTAL_SPANS:
        total = expected[:, :span].sum(axis=1)
        totals[span] = (*bounds(total, spread, holdout.limits, span), total)

    def metric(values: Array, row: int) -> float | None:
        return float(values[row]) if np.isfinite(values[row]) else None

    unusable = np.isnan(forecasts[np.maximum(selection.model, 0), np.arange(len(expected))]).any(
        axis=1
    )
    products = []
    for row, product_id in enumerate(panel.product_ids):
        model = 0 if unusable[row] else max(int(selection.model[row]), 0)
        rmse = metric(holdout.metrics.rmse, row)
        products.append(
            ProductForecast(
                product_id=product_id,
                method=MODELS[model],
                low_confidence=rmse is None,
                daily=Interval(lower[row], expected[row], upper[row]),
                totals={
                    span: (float(low[row]), float(total[row]), float(high[row]))
                    for span, (low, high, total) in totals.items()
                },
                rmse=rmse,
                wape=metric(holdout.metrics.wape, row),
                mape=metric(holdout.metrics.mape, row),
                accuracy_30=metric(holdout.accuracy, row),
            )
        )
    return products, global_model.dump(booster) if booster else None


def _forecast_cold(cold_start: pl.DataFrame) -> list[ProductForecast]:
    """Aralık, benzer ürünlerin satış hızlarının dağılımından gelir."""

    def interval(low: float, rate: float, high: float, span: int) -> tuple[float, float, float]:
        low, rate, high = low * span, rate * span, high * span
        return max(0.0, low - 2 * low**0.5), rate, high + 2 * high**0.5

    products = []
    for product_id, rate, low, high, source in cold_start.filter(pl.col("source") != "none").rows():
        daily = [np.full(HORIZON, value) for value in interval(low, rate, high, 1)]
        products.append(
            ProductForecast(
                product_id=product_id,
                method=f"similar_{source}",
                low_confidence=True,
                daily=Interval(*daily),
                totals={span: interval(low, rate, high, span) for span in TOTAL_SPANS},
                rmse=None,
                wape=None,
                mape=None,
                accuracy_30=None,
            )
        )
    return products


def run_forecast(
    data: SalesData,
    today: date,
    workers: int | None = None,
    on_progress: Callable[[float], None] = lambda _: None,
) -> ForecastResult | None:
    """Satış yoksa None döner. Tahmin edilemeyen ürünler sonuçta yer almaz.

    `on_progress` biten oranı (0-1) alır.
    """
    prepared = prepare(data, today)
    if prepared is None:
        return None
    established = prepared.features.filter(
        ~pl.col("product_id").is_in(prepared.cold_start["product_id"].to_list())
    )
    products: list[ProductForecast] = []
    artifact = None
    if not established.is_empty():
        panel = build_panel(established, prepared.end)
        with ProcessPoolExecutor(workers or max(1, (os.cpu_count() or 2) - 2)) as executor:
            products, artifact = _forecast_established(panel, executor, _Steps(on_progress))
    return ForecastResult(
        start=prepared.end + timedelta(days=1),
        products=products + _forecast_cold(prepared.cold_start),
        artifact=artifact,
    )
