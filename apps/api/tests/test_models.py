from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from app.models import (
    Booking,
    Conversation,
    Message,
    PendingAction,
    Profile,
    Trip,
    TripEvent,
    TripItem,
)


def test_models_validate_seeded_sample() -> None:
    now = datetime.now(timezone.utc)
    user_id = uuid4()
    trip_id = uuid4()
    conv_id = uuid4()
    item_id = uuid4()

    profile = Profile(user_id=user_id, display_name="Alex", preferences={"pace": "relaxed"})
    trip = Trip(
        id=trip_id,
        user_id=user_id,
        title="Kyoto Spring",
        destination="Kyoto",
        start_date=date(2027, 4, 1),
        end_date=date(2027, 4, 5),
        travellers=2,
        budget_total=Decimal("3500.00"),
        currency="USD",
        status="draft",
    )
    conv = Conversation(id=conv_id, user_id=user_id, trip_id=trip_id, created_at=now)
    msg = Message(id=uuid4(), conversation_id=conv_id, role="user", content="Plan Kyoto", created_at=now)
    item = TripItem(
        id=item_id,
        trip_id=trip_id,
        type="hotel",
        day_index=0,
        order_index=0,
        place_id="ChIJ...",
        lat=35.0116,
        lng=135.7681,
        cost=Decimal("220.00"),
        currency="USD",
        source="simulated",
        details={"name": "Ryokan Sample"},
        status="proposed",
    )
    booking = Booking(
        id=uuid4(),
        trip_id=trip_id,
        item_id=item_id,
        provider="mock",
        provider_ref="MOCK-123",
        status="confirmed",
        price=Decimal("220.00"),
        currency="USD",
        voucher={"code": "ABC"},
        policy={"refundable": True},
        created_at=now,
    )
    pending = PendingAction(
        id=uuid4(),
        trip_id=trip_id,
        kind="book_item",
        summary="Book Ryokan Sample",
        payload={"item_id": str(item_id)},
        status="pending",
        expires_at=now,
        created_at=now,
    )
    event = TripEvent(
        id=uuid4(),
        trip_id=trip_id,
        kind="trip_created",
        detail={"source": "seed"},
        created_at=now,
    )

    assert profile.preferences["pace"] == "relaxed"
    assert trip.status == "draft"
    assert conv.trip_id == trip_id
    assert msg.role == "user"
    assert item.source == "simulated"
    assert booking.status == "confirmed"
    assert pending.status == "pending"
    assert event.kind == "trip_created"
