"""The two voice intents."""

from __future__ import annotations

from datetime import datetime

import voluptuous as vol

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, intent
from homeassistant.util import dt as dt_util

from .const import INTENT_ASK, INTENT_READ
from .hub import Hub


def _when(moment: datetime) -> str:
    local = dt_util.as_local(moment)
    time = local.strftime("%I:%M %p").lstrip("0")
    days = (dt_util.now().date() - local.date()).days
    if days == 0:
        return f"at {time}"
    if days == 1:
        return f"yesterday at {time}"
    return f"on {local.strftime('%B')} {local.day}"


class AskAtlasIntent(intent.IntentHandler):
    """Send a message to Atlas."""

    intent_type = INTENT_ASK
    description = (
        "Send a message to Atlas, the owner's personal agent, who knows the "
        "owner's memory, schedule, messages, money and decisions. The reply "
        "arrives later."
    )
    # `name` is accepted because the Claude Code agent always sends the target.
    slot_schema = {
        vol.Required("message"): cv.string,
        vol.Optional("name"): cv.string,
    }

    def __init__(self, hub: Hub) -> None:
        self.hub = hub

    async def async_handle(self, intent_obj: intent.Intent) -> intent.IntentResponse:
        slots = self.async_validate_slots(intent_obj.slots)
        response = intent_obj.create_response()
        try:
            await self.hub.async_send(slots["message"]["value"])
        except HomeAssistantError as err:
            response.async_set_error(
                intent.IntentResponseErrorCode.FAILED_TO_HANDLE,
                f"I couldn't send that to Atlas. {err}",
            )
            return response
        response.async_set_speech("Sent to Atlas. Ask me later if Atlas replied.")
        return response


class ReadAtlasIntent(intent.IntentHandler):
    """Read the latest message from Atlas."""

    intent_type = INTENT_READ
    description = "Read the latest message Atlas sent to Home Assistant."
    slot_schema = {vol.Optional("name"): cv.string}

    def __init__(self, hub: Hub) -> None:
        self.hub = hub

    async def async_handle(self, intent_obj: intent.Intent) -> intent.IntentResponse:
        self.async_validate_slots(intent_obj.slots)
        response = intent_obj.create_response()
        response.async_set_speech(self._speech())
        return response

    def _speech(self) -> str:
        hub = self.hub
        if hub.message is None or hub.received_at is None:
            return "Atlas hasn't replied yet." if hub.sent_at else "Nothing from Atlas yet."
        said = f"{_when(hub.received_at)}, Atlas said: {hub.message}"
        if hub.waiting_for_reply:
            return f"Nothing new since your last message. Earlier, {said}"
        return said[0].upper() + said[1:]
