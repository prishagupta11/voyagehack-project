# Roadmap

## Phases
- [x] **Phase 0: Foundation** — Monorepo scaffold, FastAPI `/health` + CORS, Vite+React+TS+Tailwind status page, `Makefile`, `.env.example`, `.gitignore`, `README.md`, `AGENTS.md`.
- [x] **Phase 1: Data layer** — Supabase SQL migrations + RLS, Pydantic v2 models, thin aggregate repos, JWT auth dependency, `/api/trips` & `trip_items` endpoints, web anonymous auth.
- [x] **Phase 2: Tool layer** — Maps tools (Places/Routes + TTL cache + fixtures), `TravelProvider` Protocol + seeded `MockProvider` (6 destinations), `estimate_trip_cost`, plain dict tool registry + Gemini declarations.
- [x] **Phase 3: Agent brain** — `google-genai` function-calling loop, travel consultant slot-filling prompt, server-enforced approval gate (`pending_actions` + 30m TTL + quote re-check), `POST /api/chat` SSE, `POST /api/actions/{id}/approve|reject`.
- [x] **Phase 4: Chat UI** — Responsive chat + trip-placeholder layout, `useChatStream` SSE reducer/hook, tool-activity chips, quick-reply chips, `ProposalCard` with Approve/Reject, trip/conversation switcher, offline/error/a11y states.
- [x] **Phase 5: Discover and plan** — `recommend_destinations`, `compare_options`, `area_insights`, `build_itinerary` (greedy nearest-neighbour), Itinerary day-tab timeline, `@vis.gl/react-google-maps` map + fallback, hotel trust panel & compare table.
- [x] **Phase 6: Trip dashboard** — Multi-item `book_trip` with rollback, booking read/Q&A tools, `GET /api/trips/{id}/dashboard`, printable HTML `GET /api/bookings/{id}/voucher`, Trip panel tabs (`Overview`, `Itinerary`, `Bookings`, `Budget`).
- [x] **Phase 7: Adapt** — `propose_modification` cascade diff, `propose_cancellation` policy + dependents, `propose_rebooking` top-3 ranked alternatives, dev `simulate-disruption`, diff/rebook UI cards, disruption banner, `trip_events` timeline.
- [x] **Phase 8: Hardening and demo** — 15-case eval suite (`make evals`), circuit breakers, rate limit & Maps cap, structured JSON logging, `DEMO_MODE=1` offline script, `make demo-seed`, docs (`README.md`, `docs/safety.md`), deploy configs & smoke test.
- [ ] **Phase 9: Live verification** — Apply Supabase migrations & run 2-user RLS test, run live evals (`--live`), seed Supabase & test Adapt flow, walk 5-step browser demo, deploy web + API and run `smoke_test.py`.
