from datetime import date, datetime, timezone
from decimal import Decimal
import json
from uuid import UUID

from app.config import settings
from app.db import get_supabase
from app.models import TripCreate
from app.repos.bookings import create_booking
from app.repos.trips import create_trip
from app.tools.itinerary import build_itinerary
from app.tools.mock_provider import MockProvider
from app.tools.travel_provider import TravellerInfo

DEMO_USER_ID = UUID("00000000-0000-0000-0000-0000000000d0")


def build_offline_seed_snapshot() -> dict:
    """Build a deterministic 5-day Goa trip + itinerary + booking snapshot."""
    itinerary = build_itinerary(destination="Goa", num_days=5, pace="balanced")
    provider = MockProvider()
    pb = provider.book("flt-del-goa-1", TravellerInfo(name="Demo Traveller", email="demo@example.com"))
    return {
        "user_id": str(DEMO_USER_ID),
        "trip": {
            "title": "5-Day Goa Demo",
            "destination": "Goa",
            "start_date": "2027-04-01",
            "end_date": "2027-04-06",
            "travellers": 2,
            "budget_total": "45000.00",
            "currency": "INR",
            "status": "booked",
        },
        "items_count": len(itinerary.items),
        "booking": pb.model_dump(mode="json"),
    }


def main() -> int:
    if not settings.supabase_url or not settings.supabase_service_key:
        snapshot = build_offline_seed_snapshot()
        print("Supabase not configured; generated offline demo seed snapshot:")
        print(json.dumps(snapshot, indent=2, default=str))
        return 0

    sb = get_supabase()
    user_id = DEMO_USER_ID
    try:
        created = sb.auth.admin.create_user(
            {"email": "demo@travelcopilot.local", "email_confirm": True}
        )
        if created and created.user:
            user_id = UUID(created.user.id)
    except Exception:
        pass
    trip = create_trip(
        sb,
        user_id,
        TripCreate(
            title="5-Day Goa Demo",
            destination="Goa",
            start_date=date(2027, 4, 1),
            end_date=date(2027, 4, 6),
            travellers=2,
            budget_total=Decimal("45000.00"),
            currency="INR",
            status="booked",
        ),
    )
    itinerary = build_itinerary(
        trip_id=str(trip.id),
        destination="Goa",
        num_days=5,
        pace="balanced",
        sb=sb,
        user_id=user_id,
    )
    provider = MockProvider()
    pb = provider.book("flt-del-goa-1", TravellerInfo(name="Demo Traveller", email="demo@example.com"))
    booking = create_booking(
        sb,
        user_id,
        trip.id,
        None,
        "mock",
        pb.provider_ref,
        pb.status,
        pb.price,
        pb.currency,
        {**pb.voucher, "title": pb.title, "traveller_name": "Demo Traveller"},
        pb.policy.model_dump(mode="json"),
    )
    print(
        json.dumps(
            {
                "trip_id": str(trip.id),
                "items": len(itinerary.items),
                "booking_id": str(booking.id) if booking else None,
                "seeded_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
