# Roadmap

## Phases
- [x] **Phase 0: Foundation** — Monorepo scaffold, FastAPI `/health` + CORS, Vite+React+TS+Tailwind status page, `Makefile`, `.env.example`, `.gitignore`, `README.md`, `AGENTS.md`.
- [x] **Phase 1: Data layer** — Supabase SQL migrations + RLS, Pydantic v2 models, thin aggregate repos, JWT auth dependency, `/api/trips` & `trip_items` endpoints, web anonymous auth.
- [x] **Phase 2: Tool layer** — Maps tools (Places/Routes + TTL cache + fixtures), `TravelProvider` Protocol + seeded `MockProvider` (6 destinations), `estimate_trip_cost`, plain dict tool registry + Gemini declarations.
- [x] **Phase 3: Agent brain** — `google-genai` function-calling loop, travel consultant slot-filling prompt, server-enforced approval gate (`pending_actions` + 30m TTL + quote re-check), `POST /api/chat` SSE, `POST /api/actions/{id}/approve|reject`.
