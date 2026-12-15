"""sensor.atlas_message: the latest message from Atlas."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HivemindConfigEntry
from .const import MAX_STATE_CHARS, NO_MESSAGE, SENSOR_ENTITY_ID
from .hub import Hub


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HivemindConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([AtlasMessageSensor(entry.runtime_data, entry.entry_id)])


class AtlasMessageSensor(SensorEntity):
    """The state holds the text, because Assist does not show custom attributes."""

    _attr_name = "Atlas message"
    _attr_icon = "mdi:message-text"
    _attr_should_poll = False
    _unrecorded_attributes = frozenset({"message"})

    def __init__(self, hub: Hub, entry_id: str) -> None:
        self.hub = hub
        self._attr_unique_id = f"{entry_id}_atlas_message"
        self.entity_id = SENSOR_ENTITY_ID

    @property
    def native_value(self) -> str:
        if self.hub.message is None:
            return NO_MESSAGE
        text = " ".join(self.hub.message.split())
        if len(text) <= MAX_STATE_CHARS:
            return text
        return text[: MAX_STATE_CHARS - 1] + "…"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "message": self.hub.message,
            "received_at": self.hub.received_at,
            "last_sent_at": self.hub.sent_at,
            "waiting_for_reply": self.hub.waiting_for_reply,
        }

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.hub.async_listen(self.async_write_ha_state))
