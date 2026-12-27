"""Sipariş noktası ve miktarı. Yalnızca hesap yapar; veritabanına erişmez."""

from dataclasses import dataclass
from math import ceil, sqrt

import numpy as np
import numpy.typing as npt

SERVICE_FACTOR = 1.65  # tek yönlü yaklaşık %95 hizmet düzeyi
ORDER_WINDOW_DAYS = 90  # daha ilerideki siparişler önerilmez
_FALLBACK_DAYS = 30
_YEAR = 365


@dataclass(frozen=True)
class Item:
    stock: float
    daily_demand: npt.NDArray[np.float64]  # tahminin tamamı
    elapsed_days: int  # tahminin bugüne kadar geçmiş gün sayısı
    lead_time_days: int
    safety_stock: float  # 0: kullanıcı girmemiş
    rmse: float | None
    unit_cost: float | None
    whole_units: bool


@dataclass(frozen=True)
class Costs:
    order_cost: float | None
    holding_rate: float


@dataclass(frozen=True)
class Order:
    in_days: int  # 0: bugün
    quantity: float
    uses_eoq: bool
    stock_at_order: float
    lead_time_demand: float
    safety_stock: float
    reorder_point: float
    stockout_in_days: int | None


class _Demand:
    """Bugünden itibaren birikimli talep; tahmin bitince ortalama hızla sürer."""

    def __init__(self, item: Item) -> None:
        self.rate = float(item.daily_demand.mean()) if len(item.daily_demand) else 0.0
        remaining = item.daily_demand[item.elapsed_days :]
        self._total = np.concatenate([[0.0], np.cumsum(remaining)])

    def until(self, days: int) -> float:
        known = len(self._total) - 1
        extra = max(0, days - known) * self.rate
        return float(self._total[min(days, known)]) + extra

    def days_to_reach(self, amount: float) -> int | None:
        """Birikimli talebin `amount` değerine ulaştığı ilk gün sayısı."""
        if amount <= 0:
            return 0
        day = int(np.searchsorted(self._total, amount))
        if day < len(self._total):
            return day
        if self.rate <= 0:
            return None
        return len(self._total) - 1 + ceil((amount - float(self._total[-1])) / self.rate)


def safety_stock(item: Item) -> float:
    if item.safety_stock > 0:
        return item.safety_stock
    rate = _Demand(item).rate
    # Hatası ölçülemeyen üründe satışlar rastgele (Poisson) varsayılır.
    daily_error = item.rmse if item.rmse is not None else sqrt(rate)
    return SERVICE_FACTOR * daily_error * sqrt(max(item.lead_time_days, 1))


def stockout_in_days(item: Item) -> int | None:
    """Sipariş verilmezse stoğun bugünden kaç gün sonra biteceği."""
    empty = _Demand(item).days_to_reach(item.stock)
    # Talep n günde stoğa ulaşıyorsa stok n. günün içinde biter
    return None if empty is None else max(0, empty - 1)


def _economic_quantity(item: Item, costs: Costs, rate: float) -> float | None:
    if not item.unit_cost or not costs.order_cost:
        return None
    yearly = rate * _YEAR
    quantity = sqrt(2 * yearly * costs.order_cost / (costs.holding_rate * item.unit_cost))
    # Çok ucuz üründe formül yıllarca yetecek miktar önerebilir.
    return min(quantity, yearly)


def plan_order(item: Item, costs: Costs) -> Order | None:
    """Önümüzdeki 90 günde sipariş gerekmiyorsa None döner."""
    demand = _Demand(item)
    lead = item.lead_time_days
    safety = safety_stock(item)
    # Sipariş, mal geldiğinde elde emniyet stoğu kalacak son günde verilir.
    reach = demand.days_to_reach(item.stock - safety)
    if reach is None:
        return None
    day = max(0, reach - lead)
    if day > ORDER_WINDOW_DAYS:
        return None

    stock = max(0.0, item.stock - demand.until(day))
    lead_demand = demand.until(day + lead) - demand.until(day)
    reorder_point = lead_demand + safety
    economic = _economic_quantity(item, costs, demand.rate)
    if economic is None:
        cycle = demand.until(day + _FALLBACK_DAYS) - demand.until(day)
    else:
        cycle = economic
    quantity = cycle + max(0.0, reorder_point - stock)
    digits = 1 if item.whole_units else 1000
    quantity = ceil(round(quantity * digits, 6)) / digits
    if quantity <= 0:
        return None
    return Order(
        in_days=day,
        quantity=quantity,
        uses_eoq=economic is not None,
        stock_at_order=stock,
        lead_time_demand=lead_demand,
        safety_stock=safety,
        reorder_point=reorder_point,
        stockout_in_days=stockout_in_days(item),
    )
