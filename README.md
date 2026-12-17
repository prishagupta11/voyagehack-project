# AI Travel Copilot

1. `cp .env.example .env`
2. `python -m venv apps/api/.venv && apps/api/.venv/Scripts/pip install -e "apps/api[dev]"` (or `bin/pip` on Unix)
3. `npm --prefix apps/web install`
4. `make dev` (API on `:8000`, Web on `:5173`)
5. `make test && make lint`
