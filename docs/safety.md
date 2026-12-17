# Safety, Approval Gate, and Trust Signals

## Server-Enforced Approval Gate
Consequential actions (`book_trip`, `cancel_booking`, `modify_booking`, `rebook`, `apply_itinerary_change`, `propose_modification`, `propose_cancellation`, `propose_rebooking`) **never execute when called by the LLM**.

1. The tool call validates inputs, re-runs `get_quote` where relevant, and writes a `pending_actions` row with `status='pending'` and a 30-minute `expires_at`.
2. The UI renders a proposal card (`Approve` / `Reject`).
3. `POST /api/actions/{id}/approve` atomically claims the row (`pending` -> `approved`), checks expiry, re-runs `get_quote` (aborting with `409` if availability or price changed > 5%), executes with rollback on partial failure, and writes a `trip_events` audit row.

## Prompt-Injection Hygiene
- All third-party tool results and review excerpts are passed to the model inside explicit data wrappers (`untrusted_data_notice` / `<UNTRUSTED_REVIEWS>...</UNTRUSTED_REVIEWS>`).
- User and assistant text in the web UI is rendered as escaped React text nodes (no `dangerouslySetInnerHTML`).

## Trust-Signal Disclaimer & Simulated Data
- `area_insights` strips forbidden guarantee terms (`safe`, `guaranteed`) from generated summaries and always includes:
  > *"Based on public reviews and location data; not a safety or fraud guarantee."*
- All `MockProvider` inventory, bookings, and vouchers carry `source="simulated"` in API responses and a visible `Simulated` / `SIMULATED` badge in the UI and printable HTML vouchers.
