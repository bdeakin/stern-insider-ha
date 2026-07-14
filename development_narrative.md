# Development Narrative

## 2026-07-14 — Publish to GitHub

Initialized git and published the project as a public GitHub repository (`bdeakin/stern-insider-ha`) so it can be installed via HACS as a custom repository.

## 2026-07-14 — Initial integration

Built a HACS-ready Home Assistant custom component for Stern Insider Connected public leaderboards.

Discovery work against `https://sternlb.com/fj6gwr6?portrait` showed:

- Short links redirect to `insider.sternpinball.com/leaderboard/kiosk/<suite-uuid>`
- The kiosk is a Next.js app; HTML alone is a spinner, so CSS scraping is insufficient
- Live data is fetched through Next.js server actions (`getLeaderboard`, `getLeaderboardSuiteScores`, `getGameInfo`) using the `Next-Action` header and a JSON array payload such as `[{"suiteId":"..."}]`

The integration therefore resolves the URL to a suite ID, polls those actions via aiohttp, and maps the suite into HA sensors (suite metadata plus per-game top score / top player, with deeper score lists in attributes).
