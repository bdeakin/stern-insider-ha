"""Diagnostics support for Stern Insider Connected."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import SternInsiderCoordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator: SternInsiderCoordinator = hass.data[DOMAIN][entry.entry_id]
    suite = coordinator.data
    return {
        "entry": {
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "suite": {
            "suite_id": suite.suite_id,
            "name": suite.name,
            "active": suite.active,
            "location_name": suite.location_name,
            "start_when": suite.start_when,
            "end_when": suite.end_when,
            "title_codes": suite.title_codes,
            "title_count": suite.title_count,
            "kiosk_url": suite.kiosk_url,
            "titles": [
                {
                    "title_code": title.title_code,
                    "game_name": title.game_name,
                    "score_count": len(title.scores),
                    "top_player": title.top_score.nickname if title.top_score else None,
                    "top_score": title.top_score.score if title.top_score else None,
                }
                for title in suite.titles
            ],
        },
    }
