"""Sensor platform for Stern Insider Connected Leaderboard."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import LeaderboardSuite, TitleLeaderboard
from .const import ATTRIBUTION, CONF_MAX_SCORES, DEFAULT_MAX_SCORES, DOMAIN
from .coordinator import SternInsiderCoordinator


@dataclass(frozen=True, kw_only=True)
class SternSuiteSensorDescription(SensorEntityDescription):
    """Description for suite-level sensors."""

    value_fn: Callable[[LeaderboardSuite], str | int | None]
    attrs_fn: Callable[[LeaderboardSuite], dict[str, Any]] | None = None


SUITE_SENSORS: tuple[SternSuiteSensorDescription, ...] = (
    SternSuiteSensorDescription(
        key="name",
        translation_key="leaderboard_name",
        icon="mdi:trophy",
        value_fn=lambda suite: suite.name,
        attrs_fn=lambda suite: {
            "suite_id": suite.suite_id,
            "active": suite.active,
            "location_name": suite.location_name,
            "start_when": suite.start_when,
            "end_when": suite.end_when,
            "title_count": suite.title_count,
            "title_codes": suite.title_codes,
            "kiosk_url": suite.kiosk_url,
            "source_url": suite.source_url,
        },
    ),
    SternSuiteSensorDescription(
        key="location",
        translation_key="location",
        icon="mdi:map-marker",
        value_fn=lambda suite: suite.location_name,
    ),
    SternSuiteSensorDescription(
        key="title_count",
        translation_key="title_count",
        icon="mdi:pinball",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda suite: suite.title_count,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Stern Insider sensors from a config entry."""
    coordinator: SternInsiderCoordinator = hass.data[DOMAIN][entry.entry_id]
    max_scores = int(entry.options.get(CONF_MAX_SCORES, DEFAULT_MAX_SCORES))
    display_name = entry.data.get(CONF_NAME) or coordinator.data.name

    entities: list[SensorEntity] = [
        SternSuiteSensor(coordinator, entry, display_name, description)
        for description in SUITE_SENSORS
    ]

    known_titles = {title.title_code for title in coordinator.data.titles}
    for title in coordinator.data.titles:
        entities.append(
            SternTitleTopScoreSensor(
                coordinator, entry, display_name, title.title_code, max_scores
            )
        )
        entities.append(
            SternTitleTopPlayerSensor(
                coordinator, entry, display_name, title.title_code, max_scores
            )
        )

    async_add_entities(entities)

    @callback
    def _add_new_titles() -> None:
        nonlocal known_titles
        if not coordinator.data:
            return
        new_entities: list[SensorEntity] = []
        for title in coordinator.data.titles:
            if title.title_code in known_titles:
                continue
            known_titles.add(title.title_code)
            new_entities.append(
                SternTitleTopScoreSensor(
                    coordinator, entry, display_name, title.title_code, max_scores
                )
            )
            new_entities.append(
                SternTitleTopPlayerSensor(
                    coordinator, entry, display_name, title.title_code, max_scores
                )
            )
        if new_entities:
            async_add_entities(new_entities)

    entry.async_on_unload(coordinator.async_add_listener(_add_new_titles))


class SternInsiderEntity(CoordinatorEntity[SternInsiderCoordinator]):
    """Base entity for Stern Insider."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: SternInsiderCoordinator,
        entry: ConfigEntry,
        display_name: str,
    ) -> None:
        """Initialize the base entity."""
        super().__init__(coordinator)
        self._entry = entry
        self._display_name = display_name
        suite = coordinator.data
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, suite.suite_id)},
            name=display_name,
            manufacturer="Stern Pinball",
            model="Insider Connected Leaderboard",
            configuration_url=suite.kiosk_url,
        )


class SternSuiteSensor(SternInsiderEntity, SensorEntity):
    """Suite-level informational sensor."""

    entity_description: SternSuiteSensorDescription

    def __init__(
        self,
        coordinator: SternInsiderCoordinator,
        entry: ConfigEntry,
        display_name: str,
        description: SternSuiteSensorDescription,
    ) -> None:
        """Initialize the suite sensor."""
        super().__init__(coordinator, entry, display_name)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.data.suite_id}_{description.key}"

    @property
    def native_value(self) -> str | int | None:
        """Return the sensor value."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return additional attributes."""
        if not self.entity_description.attrs_fn:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)


class SternTitleSensorBase(SternInsiderEntity, SensorEntity):
    """Shared helpers for per-title sensors."""

    def __init__(
        self,
        coordinator: SternInsiderCoordinator,
        entry: ConfigEntry,
        display_name: str,
        title_code: str,
        max_scores: int,
        *,
        key_suffix: str,
    ) -> None:
        """Initialize a title sensor."""
        super().__init__(coordinator, entry, display_name)
        self._title_code = title_code.upper()
        self._max_scores = max_scores
        self._attr_unique_id = (
            f"{coordinator.data.suite_id}_{self._title_code}_{key_suffix}"
        )

    def _title(self) -> TitleLeaderboard | None:
        """Find the current title board."""
        for title in self.coordinator.data.titles:
            if title.title_code.upper() == self._title_code:
                return title
        return None

    def _score_attributes(self, title: TitleLeaderboard) -> dict[str, Any]:
        """Build shared attributes for a title."""
        scores = [entry.as_dict() for entry in title.scores[: self._max_scores]]
        top = title.top_score
        attrs: dict[str, Any] = {
            "title_code": title.title_code,
            "game_name": title.game_name,
            "score_count": len(title.scores),
            "scores": scores,
        }
        if top:
            attrs.update(
                {
                    "top_player": top.nickname,
                    "top_score": top.score,
                    "top_when": top.when,
                    "top_avatar": top.avatar,
                    "top_roles": top.roles,
                }
            )
        return attrs


class SternTitleTopScoreSensor(SternTitleSensorBase):
    """Numeric #1 score for a game title."""

    _attr_translation_key = "top_score"
    _attr_icon = "mdi:numeric"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: SternInsiderCoordinator,
        entry: ConfigEntry,
        display_name: str,
        title_code: str,
        max_scores: int,
    ) -> None:
        """Initialize the top-score sensor."""
        super().__init__(
            coordinator,
            entry,
            display_name,
            title_code,
            max_scores,
            key_suffix="top_score",
        )
        title = self._title()
        game_name = title.game_name if title else title_code
        self._attr_translation_placeholders = {"game": game_name}
        self._attr_name = f"{game_name} Top Score"

    @property
    def native_value(self) -> int | None:
        """Return the #1 score."""
        title = self._title()
        if not title or not title.top_score:
            return None
        return title.top_score.score

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return scoreboard attributes."""
        title = self._title()
        if not title:
            return None
        return self._score_attributes(title)


class SternTitleTopPlayerSensor(SternTitleSensorBase):
    """Nickname of the #1 player for a game title."""

    _attr_translation_key = "top_player"
    _attr_icon = "mdi:account-star"

    def __init__(
        self,
        coordinator: SternInsiderCoordinator,
        entry: ConfigEntry,
        display_name: str,
        title_code: str,
        max_scores: int,
    ) -> None:
        """Initialize the top-player sensor."""
        super().__init__(
            coordinator,
            entry,
            display_name,
            title_code,
            max_scores,
            key_suffix="top_player",
        )
        title = self._title()
        game_name = title.game_name if title else title_code
        self._attr_translation_placeholders = {"game": game_name}
        self._attr_name = f"{game_name} Top Player"

    @property
    def native_value(self) -> str | None:
        """Return the #1 nickname."""
        title = self._title()
        if not title or not title.top_score:
            return None
        return title.top_score.nickname

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return scoreboard attributes."""
        title = self._title()
        if not title:
            return None
        return self._score_attributes(title)
