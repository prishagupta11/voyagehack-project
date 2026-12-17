import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from app.tools.travel_provider import (
    CancelResult,
    DisruptionAlert,
    ProviderBooking,
    QuoteResult,
    TravelOffer,
    TravellerInfo,
)

CATALOG_PATH = Path(__file__).resolve().parent / "catalog.json"
PRICE_CHANGE_OFFER_ID = "flt-bom-goa-price-change"
SOLD_OUT_OFFER_ID = "htl-paris-sold-out"


class MockProvider:
    """Deterministic seeded TravelProvider implementation."""

    def __init__(self, catalog_path: Path = CATALOG_PATH) -> None:
        raw = json.loads(catalog_path.read_text(encoding="utf-8"))
        self._offers: dict[str, TravelOffer] = {
            item["id"]: TravelOffer.model_validate(item) for item in raw
        }
        self._bookings: dict[str, ProviderBooking] = {}
        self._seq = 0

    def _filter(
        self,
        category: str,
        destination: str,
        origin: str | None = None,
    ) -> list[TravelOffer]:
        dest_low = destination.strip().lower()
        results: list[TravelOffer] = []
        for offer in self._offers.values():
            if offer.category != category:
                continue
            if dest_low not in offer.destination.lower():
                continue
            if origin and offer.origin and origin.strip().upper() != offer.origin.upper():
                continue
            results.append(offer)
        return results

    def search_flights(
        self, origin: str, destination: str, depart_date: str, travellers: int = 1
    ) -> list[TravelOffer]:
        return self._filter("flight", destination, origin=origin)

    def search_hotels(
        self, destination: str, check_in: str, check_out: str, guests: int = 1
    ) -> list[TravelOffer]:
        return self._filter("hotel", destination)

    def search_transfers(self, destination: str, kind: str | None = None) -> list[TravelOffer]:
        return self._filter("transfer", destination)

    def search_activities(self, destination: str, interest: str | None = None) -> list[TravelOffer]:
        return self._filter("activity", destination)

    def get_quote(self, offer_id: str) -> QuoteResult:
        offer = self._offers.get(offer_id)
        if not offer:
            raise KeyError(f"Unknown offer_id: {offer_id}")
        if offer_id == SOLD_OUT_OFFER_ID:
            return QuoteResult(
                offer_id=offer_id,
                available=False,
                price=offer.price,
                currency=offer.currency,
                price_changed=False,
                reason="Sold out",
            )
        if offer_id == PRICE_CHANGE_OFFER_ID:
            new_price = (offer.price + Decimal("450.00")).quantize(Decimal("0.01"))
            return QuoteResult(
                offer_id=offer_id,
                available=True,
                price=new_price,
                currency=offer.currency,
                price_changed=True,
                reason="Fare updated since search",
            )
        return QuoteResult(
            offer_id=offer_id,
            available=True,
            price=offer.price,
            currency=offer.currency,
            price_changed=False,
        )

    def book(self, offer_id: str, traveller: TravellerInfo) -> ProviderBooking:
        quote = self.get_quote(offer_id)
        if not quote.available:
            raise ValueError(f"Offer {offer_id} is unavailable: {quote.reason}")
        offer = self._offers[offer_id]
        self._seq += 1
        ref = f"SIM-{self._seq:04d}"
        booking = ProviderBooking(
            provider_ref=ref,
            offer_id=offer_id,
            category=offer.category,
            title=offer.title,
            status="confirmed",
            price=quote.price,
            currency=quote.currency,
            traveller=traveller,
            policy=offer.policy,
            voucher={"confirmation_code": ref, "source": "simulated"},
        )
        self._bookings[ref] = booking
        return booking

    def get_booking(self, ref: str) -> ProviderBooking:
        booking = self._bookings.get(ref)
        if not booking:
            raise KeyError(f"Unknown booking ref: {ref}")
        return booking

    def cancel(self, ref: str) -> CancelResult:
        booking = self.get_booking(ref)
        ratio = booking.policy.refund_ratio if booking.policy.kind != "none" else Decimal("0.0")
        refund = (booking.price * ratio).quantize(Decimal("0.01"))
        penalty = (booking.price - refund).quantize(Decimal("0.01"))
        self._bookings[ref] = booking.model_copy(update={"status": "cancelled"})
        return CancelResult(
            provider_ref=ref,
            refund_amount=refund,
            penalty_amount=penalty,
            currency=booking.currency,
            policy_applied=booking.policy.description,
        )

    def modify(self, ref: str, changes: dict[str, Any]) -> ProviderBooking:
        booking = self.get_booking(ref)
        if booking.status == "cancelled":
            raise ValueError("Cannot modify a cancelled booking")
        updated_voucher = {**booking.voucher, "changes": changes}
        updated = booking.model_copy(update={"status": "modified", "voucher": updated_voucher})
        self._bookings[ref] = updated
        return updated

    def alternatives(self, ref: str) -> list[TravelOffer]:
        booking = self.get_booking(ref)
        current = self._offers[booking.offer_id]
        return [
            o
            for o in self._offers.values()
            if o.category == current.category
            and o.destination == current.destination
            and o.id != current.id
        ]

    def get_disruptions(self, ref: str) -> list[DisruptionAlert]:
        booking = self.get_booking(ref)
        if booking.category == "flight":
            return [
                DisruptionAlert(
                    provider_ref=ref,
                    severity="minor",
                    message="Simulated schedule notice: 25-minute gate delay",
                )
            ]
        return [DisruptionAlert(provider_ref=ref, severity="none", message="On schedule")]
