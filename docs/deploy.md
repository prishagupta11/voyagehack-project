# Deployment Guide

## Backend (Render or Google Cloud Run)
- Build from `apps/api/Dockerfile`:
  ```bash
  docker build -t travel-copilot-api apps/api
  ```
- Set environment variables: `GEMINI_API_KEY`, `GEMINI_MODEL`, `GOOGLE_MAPS_API_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY`, `WEB_ORIGIN`, `ENABLE_DEV_ROUTES=0`, `DEMO_MODE=0`.
- Apply SQL migrations in `supabase/migrations/` on your Supabase project before starting traffic.

## Frontend (Vercel)
- Root directory: `apps/web` (`apps/web/vercel.json` handles SPA rewrites).
- Set environment variables: `VITE_API_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_GOOGLE_MAPS_API_KEY`.

## Smoke Test
```bash
python scripts/smoke_test.py --api-url https://your-api-url --token <supabase-jwt>
```
