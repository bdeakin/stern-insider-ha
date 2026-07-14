# Version History

## 1.0.0 — 2026-07-14

- Published repository to GitHub (`bdeakin/stern-insider-ha`) for HACS custom-repo installs
- Initial HACS integration `stern_insider`
- Config flow accepts `sternlb.com` or Insider kiosk URLs
- Sensors for suite name, location, game count, and per-title top score / top player
- Options for update interval and attribute score depth
- Automatic rediscovery of Next.js server-action IDs if Stern redeploys
- Diagnostics export and `scripts/smoke_test.py`
