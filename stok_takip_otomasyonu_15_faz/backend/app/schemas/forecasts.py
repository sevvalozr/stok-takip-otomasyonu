from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TotalInterval(BaseModel):
    """%95 aralık"""

    days: int
    lower_bound: Decimal
    expected_demand: Decimal
    upper_bound: Decimal


class ForecastTotalResponse(BaseModel):
    product_id: UUID
    start_date: date = Field(description="Son satış gününün ertesi günü")
    totals: list[TotalInterval]
    method: str
    low_confidence: bool
    rmse: float | None
    wape: float | None = Field(description="Toplam hata / toplam satış")
    mape: float | None = Field(description="Yalnızca satış olan günler")
    accuracy_30: float | None = Field(
        description="30 günlük toplamların isabeti, 0-1; modelin görmediği son dönemde ölçülür"
    )
    model_version: str
    created_at: datetime


class DailyForecast(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    forecast_date: date
    lower_bound: Decimal
    expected_demand: Decimal
    upper_bound: Decimal


class SalesDay(BaseModel):
    day: date
    quantity: Decimal
    usual_limit: Decimal | None = Field(
        description="Yalnızca olağan dışı satışta: önceki satışlara göre olağan üst sınır"
    )


class SalesHistoryResponse(BaseModel):
    """İlk satıştan son satış gününe kadar her gün; satışsız gün 0'dır."""

    days: list[SalesDay]


class ProductForecastResponse(ForecastTotalResponse):
    daily: list[DailyForecast]
