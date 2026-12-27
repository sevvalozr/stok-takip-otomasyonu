"""%95 aralık: genişlik, seçime girmeyen dönemdeki gerçek hatalardan öğrenilir."""

from dataclasses import dataclass

import numpy as np

from app.ml_engine.panel import Array

SPANS = (1, 7, 30, 90)
_LOW, _HIGH = 0.025, 0.975
MIN_SAMPLES = 40
MIN_EXTREMES = 10
_MARGIN = 1.25
_DEFAULT_WIDTH = 2.5
LEVEL_ERROR = 0.5
Limits = dict[int, tuple[float, float]]


@dataclass(frozen=True)
class Spread:
    """Ürünlerin hata büyüklüğünü ortak ölçeğe çevirir."""

    rmse: Array
    mean: Array

    def width(self, span: int) -> Array:
        """`span` günlük toplamın tipik hatası.

        Günlük oynaklık sürenin kareköküyle, satış düzeyindeki yanılgı sürenin kendisiyle büyür.
        Az veride hata tesadüfen küçük çıkabilir; Poisson varyansı (= ortalama) alt sınırdır.
        """
        daily = (np.nan_to_num(self.rmse) ** 2 + self.mean) * span
        return np.asarray(np.sqrt(daily + (LEVEL_ERROR * self.mean * span) ** 2))


def _sums(values: Array, span: int) -> Array:
    """Art arda `span` günlük, örtüşmeyen toplamlar."""
    blocks = values.shape[1] // span
    return np.asarray(values[:, : blocks * span].reshape(len(values), blocks, span).sum(axis=2))


def learn_limits(actual: Array, predicted: Array, spread: Spread) -> Limits:
    """Her süre için ölçeklenmiş hatanın %2,5 ve %97,5 sınırları.

    Süre toplamları ayrı ölçülür: günlük sınırların toplamı doğru aralığı vermez.
    """
    limits: Limits = {}
    low, high = -_DEFAULT_WIDTH, _DEFAULT_WIDTH
    for span in SPANS:
        width = spread.width(span)
        known = width > 0
        error = (_sums(actual, span) - _sums(predicted, span))[known]
        scaled = (error / width[known, None]).ravel()
        scaled = scaled[np.isfinite(scaled)]
        if len(scaled) >= MIN_SAMPLES:
            low, high = (float(value) for value in np.quantile(scaled, (_LOW, _HIGH)))
        elif len(scaled) >= MIN_EXTREMES:
            # Yüzdelik için az örnek: gözlenen en uç hatalar, pay eklenerek kullanılır.
            low = min(low, float(scaled.min()) * _MARGIN)
            high = max(high, float(scaled.max()) * _MARGIN)
        else:
            low, high = min(low, -_DEFAULT_WIDTH), max(high, _DEFAULT_WIDTH)
        limits[span] = (min(low, 0.0), max(high, 0.0))
    return limits


def bounds(expected: Array, spread: Spread, limits: Limits, span: int) -> tuple[Array, Array]:
    low, high = limits[span]
    width = spread.width(span)
    if expected.ndim == 2:
        width = width[:, None]
    return np.clip(expected + low * width, 0, None), expected + high * width
