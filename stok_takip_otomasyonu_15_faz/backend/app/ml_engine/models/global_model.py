"""Firmanın tüm ürünlerinden öğrenen LightGBM modeli.

1-90 gün sonrasını doğrudan tahmin eder; yalnızca tahmin anında bilinen özellikleri kullanır.
"""

import zlib

import lightgbm as lgb
import numpy as np
import numpy.typing as npt

from app.ml_engine.panel import CALENDAR_COLUMNS, HISTORY_COLUMNS, HORIZON, Panel

MIN_TRAINING_ROWS = 5000
_ORIGIN_STEP = 7
_TRAINING_DAYS = 365
_HORIZONS_PER_ORIGIN = 12
_SAME_WEEKDAY_WEEKS = 8
_ROUNDS = 300
FEATURES = [
    *HISTORY_COLUMNS,
    *CALENDAR_COLUMNS,
    "horizon",
    "same_weekday",
    "year_ago",
    "days_since_sale",
    "age",
]
_PARAMETERS = {
    "objective": "tweedie",
    "learning_rate": 0.05,
    "num_leaves": 63,
    "min_data_in_leaf": 100,
    "seed": 1,
    "deterministic": True,
    "force_row_wise": True,
    "verbose": -1,
}
Matrix = npt.NDArray[np.float32]
Index = npt.NDArray[np.int64]


def _nanmean(values: Matrix, axis: int) -> Matrix:
    count = np.sum(~np.isnan(values), axis=axis)
    total = np.nansum(values, axis=axis)
    mean = np.divide(total, count, out=np.full(total.shape, np.nan), where=count > 0)
    return np.asarray(mean, dtype=np.float32)


def _build_rows(panel: Panel, rows: Index, origin: int, horizons: Index) -> Matrix:
    """`origin` gününün başında bilinenlerle her (ürün, ufuk) çifti için bir satır."""
    past = panel.clean[rows, :origin].astype(np.float32)
    targets = origin + horizons - 1
    weekday = np.empty((len(rows), 7), dtype=np.float32)
    for offset in range(7):
        # origin + offset ile aynı haftanın günü
        days = [origin + offset - 7 * week for week in range(1, _SAME_WEEKDAY_WEEKS + 1)]
        weekday[:, offset] = _nanmean(past[:, [day for day in days if day >= 0]], axis=1)

    year_ago = np.full((len(rows), len(horizons)), np.nan, dtype=np.float32)
    for column, target in enumerate(targets):
        if (first := target - 364 - 3) >= 0:
            year_ago[:, column] = _nanmean(past[:, first : first + 7], axis=1)

    sold = np.nan_to_num(past[:, ::-1]) > 0
    since_sale = np.where(sold.any(axis=1), sold.argmax(axis=1), origin)
    per_product = np.column_stack(
        [panel.history[rows, origin], since_sale, origin - panel.first_day[rows]]
    ).astype(np.float32)
    history_size = len(HISTORY_COLUMNS)
    count = len(horizons)
    known = np.repeat(per_product, count, axis=0)
    return np.column_stack(
        [
            known[:, :history_size],
            np.tile(panel.calendar[targets], (len(rows), 1)),
            np.tile(horizons.astype(np.float32), len(rows)),
            weekday[:, (horizons - 1) % 7].ravel(),
            year_ago.ravel(),
            known[:, history_size:],
        ]
    )


def train(panel: Panel) -> lgb.Booster | None:
    """Panelin tamamıyla eğitir; veri yetersizse None döner."""
    random = np.random.default_rng(1)
    parts: list[Matrix] = []
    labels: list[npt.NDArray[np.float64]] = []
    first_day = panel.first_day
    for origin in range(panel.days - 1, max(7, panel.days - _TRAINING_DAYS), -_ORIGIN_STEP):
        rows = np.flatnonzero(first_day <= origin - 7)
        # Hedef gün panelin dışına taşamaz: eğitim geleceği görmez.
        possible = np.arange(1, min(HORIZON, panel.days - origin) + 1)
        horizons = np.sort(
            random.choice(possible, min(len(possible), _HORIZONS_PER_ORIGIN), replace=False)
        )
        if len(rows):
            parts.append(_build_rows(panel, rows, origin, horizons))
            labels.append(panel.clean[np.ix_(rows, origin + horizons - 1)].ravel())
    if sum(len(part) for part in parts) < MIN_TRAINING_ROWS:
        return None
    label = np.concatenate(labels)
    if not np.any(label > 0):
        return None
    data = lgb.Dataset(np.concatenate(parts), label, feature_name=FEATURES)
    return lgb.train(_PARAMETERS, data, _ROUNDS)


def predict(model: lgb.Booster, panel: Panel) -> npt.NDArray[np.float64]:
    """Panelin son gününü izleyen HORIZON günün tahmini: [ürün, gün]."""
    rows = np.arange(len(panel.product_ids))
    features = _build_rows(panel, rows, panel.days, np.arange(1, HORIZON + 1))
    predicted = np.asarray(model.predict(features), dtype=np.float64)
    return np.clip(predicted, 0, None).reshape(len(rows), HORIZON)


def dump(model: lgb.Booster) -> bytes:
    """Metin biçimi: pickle'dan farklı olarak yüklenirken kod çalıştıramaz."""
    return zlib.compress(model.model_to_string().encode())


def load(data: bytes) -> lgb.Booster:
    return lgb.Booster(model_str=zlib.decompress(data).decode())
