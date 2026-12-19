# Amadeus Provider Probe Findings

- **Environment:** `test` (`https://test.api.amadeus.com`)
- **Status:** Live probe skipped — `AMADEUS_CLIENT_ID` and/or `AMADEUS_CLIENT_SECRET` are not configured in `.env` or environment.
- **Note:** Per Amadeus Self-Service documentation, `test.api.amadeus.com` serves cached/sandbox test data (`is_live=false`), while `api.amadeus.com` serves production data.
- **Configured routes to probe:**
  - Domestic (5): DEL-BOM, DEL-GOI, BLR-DEL, HYD-DEL, DEL-JAI
  - International (3): DEL-DXB, BOM-SIN, DEL-BKK
  - Hotel cities (5): GOI (Goa), JAI (Jaipur), KUU (Manali / Kullu), DEL (Delhi), BOM (Mumbai)

Run `python scripts/probe_amadeus.py` after setting `AMADEUS_CLIENT_ID` and `AMADEUS_CLIENT_SECRET` in `.env` to populate live counts and currencies.
