"""Senaryo hesabının ortak örnekleri: python -m tests.scenario_cases

Sipariş hesabı değişirse çalıştırılır; arayüz testleri aynı dosyayı okur.
"""

import json
from pathlib import Path
from typing import Any

import numpy as np

from app.services.reorder import Costs, Item, plan_order, stockout_in_days

PATH = Path(__file__).resolve().parents[2] / "frontend" / "tests" / "scenario-cases.json"
_DEMANDS = (-50, -25, 0, 10, 25, 100)
_DELAYS = (0, 5, 30)


def _case(random: np.random.Generator, index: int) -> dict[str, Any]:
    level = float(random.choice([0.3, 5, 40]))
    week = [round(float(value), 3) for value in random.uniform(0.2, 2, 7) * level]
    demand, delay = _DEMANDS[index % len(_DEMANDS)], _DELAYS[index % len(_DELAYS)]
    case: dict[str, Any] = {
        "week": week,
        "stock": 0 if index % 20 == 0 else round(level * float(random.uniform(0, 160)), 3),
        "elapsed_days": int(random.choice([0, 3, 20, 120])),
        "lead_time_days": int(random.choice([0, 7, 45])),
        "safety_stock": round(level * float(random.uniform(0.1, 15)), 3),
        "demand_change": demand,
        "delay_days": delay,
    }
    item = Item(
        stock=case["stock"],
        daily_demand=np.resize(np.array(week), 90) * (1 + demand / 100),
        elapsed_days=case["elapsed_days"],
        lead_time_days=case["lead_time_days"] + delay,
        safety_stock=case["safety_stock"],
        rmse=None,
        unit_cost=None,
        whole_units=False,
    )
    order = plan_order(item, Costs(None, 0.2))
    return case | {
        "stockout_day": stockout_in_days(item),
        # 90 günden uzaktaki sipariş önerilmez
        "order_day": order.in_days if order else None,
    }


def build() -> list[dict[str, Any]]:
    random = np.random.default_rng(13)
    return [_case(random, index) for index in range(180)]


if __name__ == "__main__":
    PATH.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8", newline="\n")
