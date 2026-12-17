from decimal import Decimal

from app.tools.mock_provider import PRICE_CHANGE_OFFER_ID, SOLD_OUT_OFFER_ID, MockProvider
from app.tools.travel_provider import TravelProvider, TravellerInfo


def test_mock_provider_satisfies_protocol_and_catalog() -> None:
    provider = MockProvider()
    assert isinstance(provider, TravelProvider)

    for dest in ("Goa", "Jaipur", "Bali", "Dubai", "Paris", "Tokyo"):
        hotels = provider.search_hotels(dest, "2027-04-01", "2027-04-04")
        assert len(hotels) >= 1
        assert all(h.source == "simulated" for h in hotels)

    flights = provider.search_flights("DEL", "Goa", "2027-04-01")
    assert len(flights) >= 1
    assert flights[0].source == "simulated"


def test_book_and_cancel_returns_policy_refund() -> None:
    provider = MockProvider()
    traveller = TravellerInfo(name="Asha Rao", email="asha@example.com")

    # Partial policy: 50% refund on act-goa-1 (price 2200.00 -> refund 1100.00, penalty 1100.00)
    booking = provider.book("act-goa-1", traveller)
    assert booking.status == "confirmed"
    assert provider.get_booking(booking.provider_ref).provider_ref == booking.provider_ref

    cancelled = provider.cancel(booking.provider_ref)
    assert cancelled.refund_amount == Decimal("1100.00")
    assert cancelled.penalty_amount == Decimal("1100.00")


def test_get_quote_flags_price_change_and_sold_out() -> None:
    provider = MockProvider()

    changed = provider.get_quote(PRICE_CHANGE_OFFER_ID)
    assert changed.available is True
    assert changed.price_changed is True
    assert changed.price == Decimal("4650.00")

    sold_out = provider.get_quote(SOLD_OUT_OFFER_ID)
    assert sold_out.available is False
    assert sold_out.reason == "Sold out"


def test_modify_alternatives_and_disruptions() -> None:
    provider = MockProvider()
    traveller = TravellerInfo(name="Asha Rao", email="asha@example.com")
    booking = provider.book("flt-del-goa-1", traveller)

    modified = provider.modify(booking.provider_ref, {"seat": "12A"})
    assert modified.status == "modified"
    assert provider.alternatives(booking.provider_ref)
    assert provider.get_disruptions(booking.provider_ref)[0].severity == "minor"
