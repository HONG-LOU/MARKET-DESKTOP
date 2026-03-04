from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field


def _to_float(value: object) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        normalized = value.replace(",", "").strip()
        return float(normalized)
    raise TypeError(f"Unsupported numeric value: {type(value)!r}")


class WatchTarget(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: Annotated[str, Field(min_length=1, max_length=24)]
    name: Annotated[str, Field(min_length=1, max_length=32)]
    market_symbol: str | None = None
    currency: Annotated[str, Field(min_length=1, max_length=12)] = "USD"


class QuoteItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: Annotated[str, Field(min_length=1, max_length=24)]
    name: Annotated[str, Field(min_length=1, max_length=32)]
    price: Annotated[float, BeforeValidator(_to_float)]
    change_percent: Annotated[float, BeforeValidator(_to_float)]
    currency: Annotated[str, Field(min_length=1, max_length=12)] = "USD"
    source: Annotated[str, Field(min_length=1, max_length=16)] = "yahoo"

    @property
    def trend(self) -> Literal["up", "down", "flat"]:
        if self.change_percent > 0:
            return "up"
        if self.change_percent < 0:
            return "down"
        return "flat"


class QuoteBatch(BaseModel):
    items: list[QuoteItem]
    updated_at_text: Annotated[str, Field(min_length=1, max_length=32)]
