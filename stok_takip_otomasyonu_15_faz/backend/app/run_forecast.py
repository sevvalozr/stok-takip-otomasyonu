"""Komut satırından tahmin: python -m app.run_forecast <firma-kodu>"""

import asyncio
import sys

from app.database import find_tenant_id
from app.services.forecast_service import generate_forecasts


async def main(slug: str) -> str:
    tenant_id = await find_tenant_id(slug)
    if tenant_id is None:
        return "Firma bulunamadı."
    version = await generate_forecasts(tenant_id)
    return f"Tahmin kaydedildi: {version}" if version else "Tahmin için satış verisi yok."


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(asyncio.run(main(sys.argv[1])))
