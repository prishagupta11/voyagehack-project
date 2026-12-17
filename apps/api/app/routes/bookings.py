import html
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from supabase import Client

from app.auth import get_current_user_id
from app.db import get_supabase
from app.repos.bookings import get_booking
from app.repos.trips import get_trip

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


@router.get("/{booking_id}/voucher", response_class=HTMLResponse)
def get_booking_voucher(
    booking_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> HTMLResponse:
    booking = get_booking(sb, user_id, booking_id)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    trip = get_trip(sb, user_id, booking.trip_id)

    ref = html.escape(booking.provider_ref)
    title = html.escape(str(booking.voucher.get("title") or "Travel Booking"))
    traveller = html.escape(str(booking.voucher.get("traveller_name") or "Traveller"))
    dates = html.escape(
        f"{trip.start_date or 'TBD'} to {trip.end_date or 'TBD'}" if trip else "TBD"
    )
    provider = html.escape(booking.provider)
    policy_desc = html.escape(str(booking.policy.get("description") or "See provider terms"))
    price = html.escape(f"{booking.price} {booking.currency}")
    booking_status = html.escape(booking.status)

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Voucher {ref}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #0f172a; }}
    .banner {{ background: #fef3c7; border: 1px solid #f59e0b; padding: 0.75rem 1rem; font-weight: 700; margin-bottom: 1.5rem; }}
    .card {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 1.5rem; max-width: 640px; }}
    dt {{ font-weight: 600; margin-top: 0.75rem; color: #475569; font-size: 0.85rem; }}
    dd {{ margin: 0.2rem 0 0 0; font-size: 1rem; }}
    @media print {{ .no-print {{ display: none; }} body {{ margin: 0.5in; }} }}
  </style>
</head>
<body>
  <div class="banner">SIMULATED BOOKING VOUCHER — FOR DEMO PURPOSES ONLY</div>
  <div class="card">
    <h1>{title}</h1>
    <dl>
      <dt>Confirmation Number</dt><dd>{ref}</dd>
      <dt>Status</dt><dd>{booking_status}</dd>
      <dt>Traveller</dt><dd>{traveller}</dd>
      <dt>Trip Dates</dt><dd>{dates}</dd>
      <dt>Provider</dt><dd>{provider}</dd>
      <dt>Total Price</dt><dd>{price}</dd>
      <dt>Cancellation Policy</dt><dd>{policy_desc}</dd>
    </dl>
    <p class="no-print"><button onclick="window.print()">Print / Save as PDF</button></p>
  </div>
</body>
</html>"""
    return HTMLResponse(content=page)
