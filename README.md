# Stern Insider Connected Leaderboard

Home Assistant custom integration (HACS) that pulls scores from a public [Stern Insider Connected](https://insider.sternpinball.com) leaderboard kiosk URL and exposes them as sensors.

## Example URL

```text
https://sternlb.com/fj6gwr6?portrait
```

Short `sternlb.com` links and full Insider kiosk URLs both work:

```text
https://insider.sternpinball.com/leaderboard/kiosk/<suite-id>
```

## What you get

Each configured leaderboard becomes one Home Assistant device with:

| Entity | Example |
|--------|---------|
| Leaderboard | `2026 Leaderboard` (+ suite metadata attributes) |
| Location | `NJPINBLAKE's Gameroom` |
| Games | `8` |
| Per-game top score | numeric high score |
| Per-game top player | nickname of #1 |

Each game sensor also includes a `scores` attribute (configurable depth) with rank, score, nickname, timestamp, and roles.

## Install with HACS

1. In HACS → Integrations → ⋮ → Custom repositories, add this repo as an **Integration**.
2. Search for **Stern Insider Connected Leaderboard** and install.
3. Restart Home Assistant.
4. Settings → Devices & Services → Add Integration → **Stern Insider Connected Leaderboard**.
5. Paste your public kiosk URL.

### Manual install

Copy `custom_components/stern_insider` into your Home Assistant `config/custom_components/` folder, then restart and add the integration as above.

## Options

After setup, open the integration options to change:

- **Update interval** (default 300 seconds; minimum 60)
- **Scores kept in attributes** per game (default 10)

## How it works

Stern’s kiosk pages are Next.js apps. The HTML itself is mostly a loader; scores come from public server actions used by the kiosk UI:

1. Resolve `sternlb.com/...` → suite UUID via HTTP redirect
2. Call `getLeaderboard` for suite metadata / game title codes
3. Call `getLeaderboardSuiteScores` for the scoreboard
4. Call `getGameInfo` once to map codes like `DND` → `Dungeons & Dragons`

If Stern redeploys and the action IDs change, the client rediscovers them from the kiosk JavaScript bundles.

## Notes

- Only **public kiosk** leaderboards are supported (the same URLs used for TV/signage displays).
- Poll politely. The default 5-minute interval is enough for home dashboards; the live kiosk UI refreshes more aggressively than HA needs.
- This is an unofficial community integration and is not affiliated with Stern Pinball.

## Development

```bash
python3 scripts/smoke_test.py https://sternlb.com/fj6gwr6?portrait
```

That script exercises URL resolution and score fetching without Home Assistant.
