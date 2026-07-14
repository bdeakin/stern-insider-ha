# Architecture

## Overview

`stern_insider` is a HACS Home Assistant integration that polls a public Stern Insider Connected leaderboard kiosk and creates sensors for suite metadata and per-game high scores.

```text
sternlb.com/<short-id>
        │  302 redirect
        ▼
insider.sternpinball.com/leaderboard/kiosk/<suite-uuid>
        │  Next.js server actions (POST + Next-Action header)
        ▼
SternInsiderClient ──► SternInsiderCoordinator ──► Sensors
```

## Components

| Module | Role |
|--------|------|
| `api.py` | Resolve short URLs, call kiosk server actions, parse flight JSON, map game codes |
| `coordinator.py` | `DataUpdateCoordinator` polling wrapper |
| `config_flow.py` | UI setup (URL + name) and options (interval / max scores) |
| `sensor.py` | Suite sensors + per-title top score / top player entities |
| `diagnostics.py` | Downloadable suite summary for troubleshooting |

## Data model

- **LeaderboardSuite** – one kiosk suite (UUID, name, location, date range, titles)
- **TitleLeaderboard** – one game title code with ordered `ScoreEntry` rows
- **ScoreEntry** – rank, score, nickname, timestamp, avatar, roles

## Device / entity layout

One HA device per suite (`identifiers={(DOMAIN, suite_id)}`).

Entities:

1. Suite name / location / title count
2. For each title code: top score (numeric) and top player (string)
3. Full top-N score list lives in entity attributes (`scores`)

## Resilience

Server-action IDs are hashed deployment artifacts. The client ships known IDs and, on HTTP 5xx or unparseable responses, scrapes the kiosk page JS bundles to rediscover `getLeaderboard`, `getLeaderboardSuiteScores`, and `getGameInfo`.

## Boundaries

- Public kiosk URLs only (no Insider login / private boards)
- Cloud polling IoT class; no local push
- No official Stern API guarantee — reverse-engineered from the public kiosk UI

## Distribution

- HACS-compatible layout (`custom_components/stern_insider`, `hacs.json`, README)
- Intended GitHub home: `https://github.com/bdeakin/stern-insider-ha`
