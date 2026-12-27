"""Her ürünü tek başına tahmin eden modeller. Girdi: ürünün günlük geçmişi."""

import logging
from concurrent.futures import Executor

import numpy as np
from statsforecast.models import AutoETS, CrostonSBA

from app.ml_engine.panel import HORIZON, Array

MIN_ETS_DAYS = 56
MAX_ETS_DAYS = 365
# Trendsiz, toplamsal haftalık örüntü. Gerçek satışlarda geniş aramayla aynı hatayı verdi,
# yaklaşık on kat hızlıydı; trend 90 gün ileriye uzatıldığında da yanıltır.
_ETS_MODEL = "ANA"
INTERMITTENT_RATIO = 0.5
_BASELINE_WEEKS = 4
_logger = logging.getLogger(__name__)


def seasonal_average(history: Array) -> Array:
    """Son dört haftanın aynı gününün ortalaması; diğer modellerin geçmesi gereken ölçü."""
    recent = history[-7 * _BASELINE_WEEKS :]
    # Haftalar sondan hizalanır; eksik günler baştadır.
    padded = np.concatenate([np.full(-len(recent) % 7, np.nan), recent]).reshape(-1, 7)
    counts = np.sum(~np.isnan(padded), axis=0)
    week = np.divide(np.nansum(padded, axis=0), counts, out=np.zeros(7), where=counts > 0)
    return np.resize(week, HORIZON)


def _fit(history: Array) -> dict[str, Array]:
    """Ürüne uygun istatistiksel modellerin tahminleri."""
    results: dict[str, Array] = {}
    models = {}
    if len(history) >= MIN_ETS_DAYS and np.any(history[-MIN_ETS_DAYS:] > 0):
        models["ets"] = AutoETS(season_length=7, model=_ETS_MODEL)
    if np.mean(history == 0) > INTERMITTENT_RATIO and np.count_nonzero(history) >= 3:
        models["croston"] = CrostonSBA()
    for name, model in models.items():
        try:
            mean = model.forecast(y=history[-MAX_ETS_DAYS:], h=HORIZON)["mean"]
        except Exception:  # tek ürünün uyumsuz verisi tüm firmayı durdurmasın
            _logger.warning("%s modeli bir üründe hesaplanamadı", name)
            continue
        if np.all(np.isfinite(mean)):
            results[name] = np.clip(np.asarray(mean, dtype=np.float64), 0, None)
    return results


def forecast_products(histories: list[Array], executor: Executor) -> dict[str, Array]:
    """Model adı -> [ürün, gün] tahminleri; modelin uygulanamadığı ürün NaN kalır."""
    fitted = list(executor.map(_fit, histories, chunksize=8))
    result = {"baseline": np.array([seasonal_average(history) for history in histories])}
    for name in ("ets", "croston"):
        empty = np.full(HORIZON, np.nan)
        result[name] = np.array([item.get(name, empty) for item in fitted])
    return result
