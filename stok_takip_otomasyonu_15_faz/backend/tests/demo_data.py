"""Bir firmaya uydurma ürün ve 2 yıllık satış ekler: python -m tests.demo_data <firma-kodu>

Yalnızca geliştirme içindir. Var olan kayıtları değiştirmez; ikinci kez çalıştırılmaz.
"""

import asyncio
import sys
from datetime import date, timedelta
from typing import Any
from uuid import UUID

import numpy as np
from sqlalchemy import insert, select

from app.core.clock import today
from app.database import find_tenant_id, tenant_session
from app.models import MovementType, Product, SalesHistory, StockMovement
from app.services.forecast_service import generate_forecasts

DAYS = 730
_PREFIX = "DEMO-"
# ad, kategori, günlük ortalama satış, stok, teslim süresi, düzensizlik (0: her gün benzer)
PRODUCTS: tuple[tuple[str, str, float, int, int | None, float], ...] = (
    ("A4 Fotokopi Kağıdı", "Kağıt", 40, 900, 5, 0.1),
    ("Kurşun Kalem", "Kalem", 60, 700, 7, 0.15),
    ("Tükenmez Kalem", "Kalem", 45, 2600, 7, 0.15),
    ("Fosforlu Kalem", "Kalem", 18, 90, 10, 0.3),
    ("Tahta Kalemi", "Kalem", 12, 500, 10, 0.3),
    ("Çizgili Defter", "Defter", 35, 1500, 14, 0.2),
    ("Kareli Defter", "Defter", 28, 300, 14, 0.2),
    ("Spiralli Defter", "Defter", 15, 1100, 14, 0.4),
    ("Ajanda", "Defter", 4, 250, 21, 0.8),
    ("Silgi", "Kırtasiye", 30, 450, None, 0.2),
    ("Kalemtıraş", "Kırtasiye", 16, 40, None, 0.3),
    ("Cetvel", "Kırtasiye", 10, 600, None, 0.4),
    ("Yapıştırıcı", "Kırtasiye", 20, 380, 6, 0.3),
    ("Makas", "Kırtasiye", 5, 30, 12, 0.6),
    ("Zımba Teli", "Ofis", 14, 0, 4, 0.4),
    ("Dosya", "Ofis", 25, 2400, 8, 0.3),
    ("Klasör", "Ofis", 9, 160, 8, 0.5),
    ("Hesap Makinesi", "Ofis", 1.2, 45, 25, 1.2),
    ("Beyaz Tahta", "Ofis", 0.3, 12, 30, 2.0),
    ("Bant", "Ofis", 22, 520, 5, 0.25),
)


def sales_of(index: int, end: date) -> list[tuple[date, int]]:
    """Hafta sonu düşen, yıl içinde dalgalanan ve birkaç sıçraması olan satışlar."""
    random = np.random.default_rng(index)
    _, _, level, _, _, noise = PRODUCTS[index]
    days = [end - timedelta(days=DAYS - 1 - offset) for offset in range(DAYS)]
    week = np.array([0.45 if day.weekday() >= 5 else 1.2 for day in days])
    year = np.array([1 + 0.2 * np.sin(2 * np.pi * day.timetuple().tm_yday / 365) for day in days])
    shape = 1 / max(noise, 0.05) ** 2
    amounts = random.poisson(level * week * year * random.gamma(shape, 1 / shape, DAYS))
    # Biri son 60 günde olan üç büyük toptan alım
    for spike in (*random.integers(200, DAYS - 90, 2), DAYS - 1 - random.integers(20, 60)):
        amounts[spike] = int(level * 6) + 5
    return [(day, int(amount)) for day, amount in zip(days, amounts, strict=True) if amount]


async def add_demo_data(tenant_id: UUID, count: int = len(PRODUCTS)) -> None:
    end = today() - timedelta(days=1)
    async with tenant_session(tenant_id) as session:
        existing = select(Product.id).where(Product.sku.startswith(_PREFIX))
        if await session.scalar(existing.limit(1)):
            raise SystemExit("Deneme verisi bu firmada zaten var.")
        for index, (name, category, level, stock, lead, _) in enumerate(PRODUCTS[:count]):
            product = Product(
                tenant_id=tenant_id,
                sku=f"{_PREFIX}{index + 1:02}",
                name=name,
                category=category,
                current_stock=stock,
                min_stock_threshold=round(level * 5),
                lead_time_days=lead,
            )
            session.add(product)
            await session.flush()
            owned: dict[str, Any] = {"tenant_id": tenant_id, "product_id": product.id}
            if stock:
                session.add(
                    StockMovement(
                        **owned,
                        user_id=None,
                        movement_type=MovementType.GIRIS,
                        quantity=stock,
                        note="Deneme verisi",
                    )
                )
            rows = [owned | {"sale_date": day, "quantity": n} for day, n in sales_of(index, end)]
            await session.execute(insert(SalesHistory), rows)


async def main(slug: str) -> None:
    tenant_id = await find_tenant_id(slug)
    if tenant_id is None:
        raise SystemExit("Firma bulunamadı.")
    await add_demo_data(tenant_id)
    print("Ürünler ve satışlar eklendi; tahmin hesaplanıyor…")
    print("Tahmin:", await generate_forecasts(tenant_id))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1]))
