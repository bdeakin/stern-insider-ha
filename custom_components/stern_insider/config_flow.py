"""Config flow for Stern Insider Connected Leaderboard."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME, CONF_SCAN_INTERVAL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    SternInsiderApiError,
    SternInsiderClient,
    SternInsiderInvalidUrlError,
)
from .const import (
    CONF_MAX_SCORES,
    CONF_URL,
    DEFAULT_MAX_SCORES,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MIN_SCAN_INTERVAL_SECONDS,
)


def _scan_interval_seconds(value: Any) -> int:
    """Normalize scan interval from options/data."""
    try:
        seconds = int(value)
    except (TypeError, ValueError):
        return int(DEFAULT_SCAN_INTERVAL.total_seconds())
    return max(seconds, MIN_SCAN_INTERVAL_SECONDS)


class SternInsiderConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Stern Insider Connected."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return SternInsiderOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            url = user_input[CONF_URL].strip()
            name = (user_input.get(CONF_NAME) or "").strip() or DEFAULT_NAME
            client = SternInsiderClient(async_get_clientsession(self.hass))

            try:
                suite_id, _ = await client.resolve_suite(url)
                suite = await client.fetch_suite(url)
            except SternInsiderInvalidUrlError:
                errors["base"] = "invalid_url"
            except SternInsiderApiError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(suite_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=name if name != DEFAULT_NAME else suite.name,
                    data={
                        CONF_URL: url,
                        CONF_NAME: name if name != DEFAULT_NAME else suite.name,
                    },
                    options={
                        CONF_SCAN_INTERVAL: int(
                            DEFAULT_SCAN_INTERVAL.total_seconds()
                        ),
                        CONF_MAX_SCORES: DEFAULT_MAX_SCORES,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_URL): str,
                    vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
                }
            ),
            errors=errors,
        )


class SternInsiderOptionsFlow(OptionsFlow):
    """Handle options for an existing entry."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_SCAN_INTERVAL: _scan_interval_seconds(
                        user_input.get(CONF_SCAN_INTERVAL)
                    ),
                    CONF_MAX_SCORES: max(
                        1, int(user_input.get(CONF_MAX_SCORES) or DEFAULT_MAX_SCORES)
                    ),
                },
            )

        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_SCAN_INTERVAL,
                        default=_scan_interval_seconds(
                            options.get(
                                CONF_SCAN_INTERVAL,
                                int(DEFAULT_SCAN_INTERVAL.total_seconds()),
                            )
                        ),
                    ): vol.All(vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL_SECONDS)),
                    vol.Optional(
                        CONF_MAX_SCORES,
                        default=int(options.get(CONF_MAX_SCORES, DEFAULT_MAX_SCORES)),
                    ): vol.All(vol.Coerce(int), vol.Range(min=1, max=50)),
                }
            ),
        )


def scan_interval_from_entry(entry: ConfigEntry) -> timedelta:
    """Return scan interval for a config entry."""
    seconds = _scan_interval_seconds(
        entry.options.get(
            CONF_SCAN_INTERVAL, int(DEFAULT_SCAN_INTERVAL.total_seconds())
        )
    )
    return timedelta(seconds=seconds)
