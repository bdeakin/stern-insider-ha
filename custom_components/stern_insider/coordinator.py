"""Data update coordinator for Stern Insider Connected."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import LeaderboardSuite, SternInsiderClient, SternInsiderError
from .const import CONF_URL, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class SternInsiderCoordinator(DataUpdateCoordinator[LeaderboardSuite]):
    """Periodically fetch a Stern kiosk leaderboard suite."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        *,
        scan_interval: timedelta | None = None,
    ) -> None:
        """Initialize the coordinator."""
        self.entry = entry
        self.client = SternInsiderClient(async_get_clientsession(hass))
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}:{entry.entry_id}",
            update_interval=scan_interval or DEFAULT_SCAN_INTERVAL,
        )

    async def _async_update_data(self) -> LeaderboardSuite:
        """Fetch the latest suite data."""
        url = self.entry.data[CONF_URL]
        try:
            return await self.client.fetch_suite(url)
        except SternInsiderError as err:
            raise UpdateFailed(str(err)) from err
