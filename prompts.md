# Prompts

## Original request

Build a HACS integration for Stern Insider Connected that takes a publicly available leaderboard URL and scrapes the data into Home Assistant entities.

## Clarifying input

Typical URL form:

```text
https://sternlb.com/fj6gwr6?portrait
```

## Implementation constraints inferred from discovery

- Prefer the public JSON used by the kiosk over brittle HTML scraping
- Support short `sternlb.com` links and full Insider kiosk URLs
- Expose one device per leaderboard suite with per-game entities
- Keep polling conservative for home use; make interval configurable

## Follow-up requests

- Help deploy into a Home Assistant environment
- Push the project to GitHub for HACS installation
