# AI Travel Copilot

Agentic virtual travel assistant for the full travel lifecycle: intent discovery, option comparison, route-aware day-by-day itinerary building, approval-gated bookings & budget tracking, and disruption adaptation.

## Quickstart
1. `cp .env.example .env`
2. `python -m venv apps/api/.venv && apps/api/.venv/Scripts/pip install -e "apps/api[dev]"` (or `bin/pip` on Unix)
3. `npm --prefix apps/web install`
4. `make dev` (API on `:8000`, Web on `:5173`)
5. `make test && make lint && make evals`

## Architecture

```mermaid
flowchart LR
  Web["React + Vite + Tailwind (apps/web)"] -->|SSE + REST + JWT| API["FastAPI Orchestrator (apps/api)"]
  API -->|Function Calling| Gemini["Gemini (google-genai)"]
  API -->|Places + Routes| Maps["Google Maps APIs / Offline Fixtures"]
  API -->|Inventory + Quotes| Mock["MockProvider (Simulated)"]
  API -->|RLS + Auth| DB["Supabase Postgres"]
```

## Environment Variables
| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Gemini API key (optional when `DEMO_MODE=1`) |
| `GEMINI_MODEL` | Model ID (default `gemini-2.5-flash`) |
| `GOOGLE_MAPS_API_KEY` | Places (New) + Routes API key (optional; uses offline fixtures when missing) |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY` | Supabase project credentials |
| `WEB_ORIGIN` | Allowed CORS origin for the web app |
| `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_GOOGLE_MAPS_API_KEY` | Frontend Supabase & Maps JS keys |
| `DEMO_MODE` | Set `1` for offline demo mode (recorded Gemini + Maps fixtures) |

## Registered Tools
- **Maps**: `search_places`, `get_place_details`, `nearby_amenities`, `route_matrix`, `compute_route`
- **Discovery & Planning**: `recommend_destinations`, `compare_options`, `area_insights`, `build_itinerary`, `estimate_trip_cost`
- **Travel Provider (Simulated)**: `search_flights`, `search_hotels`, `search_transfers`, `search_activities`, `get_quote`, `get_disruptions`
- **Booking Reads**: `list_bookings`, `get_booking`, `get_voucher`, `answer_booking_question`
- **Approval-Gated Proposals**: `book_trip`, `cancel_booking`, `modify_booking`, `rebook`, `apply_itinerary_change`, `propose_modification`, `propose_cancellation`, `propose_rebooking`

## Limits & Safeguards
- Max `8` tool iterations per chat turn; `15s` per-tool timeout; `30m` `pending_actions` TTL.
- Per-user chat rate limit (`20` req/min default), per-trip Maps call cap (`30` default), and circuit breakers on Maps and Gemini.
- See [docs/safety.md](docs/safety.md) and [docs/deploy.md](docs/deploy.md).
