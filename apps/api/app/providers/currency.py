from decimal import Decimal
import json
from typing import Any

from app.config import settings
from app.providers.models import Price


def convert_to_inr(price: Price | None) -> tuple[Price | None, dict[str, Any]]:
    """Convert price to INR ONLY when an explicit FX rate and timestamp are configured."""
    if price is None or price.currency == "INR":
        return price, {}
    if not settings.fx_rates_json.strip() or not settings.fx_updated_at.strip():
        return price, {}
    try:
        rates = json.loads(settings.fx_rates_json)
    except Exception:
        return price, {}
    raw_rate = rates.get(price.currency)
    if raw_rate is None:
        return price, {}
    try:
        rate = Decimal(str(raw_rate))
        if rate <= 0:
            return price, {}
    except Exception:
        return price, {}
    converted = (price.amount * rate).quantize(Decimal("0.01"))
    meta = {
        "original_amount": str(price.amount),
        "original_currency": price.currency,
        "fx_updated_at": settings.fx_updated_at,
    }
    return Price(amount=converted, currency="INR"), meta
