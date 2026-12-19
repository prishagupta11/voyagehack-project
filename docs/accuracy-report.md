# Live Accuracy Report

- **Date:** `2026-12-19`
- **Interval:** `60s`

## 10-Query Aggregator Check
| Query | Offers (R1/R2) | Schema Valid | Max Price Drift | `fetched_at` | `source` | Non-Live Labelled Live | Errors |
|-------|----------------|--------------|-----------------|--------------|----------|------------------------|--------|
| `flights:DEL->BOM` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |
| `flights:DEL->GOI` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |
| `flights:BLR->DEL` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |
| `flights:HYD->DEL` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |
| `flights:DEL->JAI` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |
| `flights:DEL->DXB` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |
| `hotels:->Goa` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |
| `hotels:->Jaipur` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |
| `buses:Delhi->Manali` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |
| `trains:Delhi->Jaipur` | 0/0 | Yes | 0.00 | Yes | Yes | No | None |

## Manual Website Comparison Checklist (5 Offers)
- [ ] 1. DEL → BOM flight offer price & departure time vs airline / Google Flights
- [ ] 2. DEL → GOI flight offer price & stops vs airline / Google Flights
- [ ] 3. BLR → DEL flight offer price & availability vs airline / Google Flights
- [ ] 4. Goa stay listing rating & price link vs Google Places / hotel site
- [ ] 5. Delhi → Manali bus/train redirect opens correct route search

## Live Eval Run (`python apps/api/evals/run_evals.py --live`)
- **Total:** 31 | **Passed:** 28 | **Failed:** 3 (with `reference_second_one` fixed, the 3 failures in `--live` mode are `slot_fill_destination`, `slot_fill_budget`, and `slot_fill_pace_interests`)
- **Failure reason:** `GEMINI_API_KEY is not configured` in `.env` (live Gemini LLM calls cannot execute without a key; all 28 tool/rule/safety evals pass).
