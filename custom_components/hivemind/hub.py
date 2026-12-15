"""Sends messages to Atlas and keeps the latest message Atlas sent back."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime

import aiohttp

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, MAX_MESSAGE_CHARS

FOOTER = (
    "(Sent from Home Assistant. To answer, call the Home Assistant action "
    "hivemind.post_to_claude with a short plain-text message.)"
)


def _clean(message: str) -> str:
    message = message.strip()
    if not message:
        raise ServiceValidationError("The message is empty")
    if len(message) > MAX_MESSAGE_CHARS:
        raise ServiceValidationError(
            f"The message is longer than {MAX_MESSAGE_CHARS} characters"
        )
    return message


class Hub:
    """State shared by the actions, the intents and the sensor."""

    def __init__(self, hass: HomeAssistant, url: str) -> None:
        self.hass = hass
        self.url = url
        self.message: str | None = None
        self.received_at: datetime | None = None
        self.sent_at: datetime | None = None
        self._store: Store[dict[str, str | None]] = Store(hass, 1, DOMAIN)
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.message = data.get("message")
        self.received_at = dt_util.parse_datetime(data.get("received_at") or "")
        self.sent_at = dt_util.parse_datetime(data.get("sent_at") or "")

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "message": self.message,
                "received_at": self.received_at and self.received_at.isoformat(),
                "sent_at": self.sent_at and self.sent_at.isoformat(),
            }
        )

    @property
    def waiting_for_reply(self) -> bool:
        """True when something was sent after Atlas's latest message."""
        return self.sent_at is not None and (
            self.received_at is None or self.sent_at > self.received_at
        )

    @callback
    def async_listen(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    async def async_send(self, message: str) -> None:
        """POST a message to the hivemind drop endpoint."""
        text = f"{_clean(message)}\n\n{FOOTER}"
        # Taken before the request, so a reply that arrives during it counts.
        started = dt_util.utcnow()
        try:
            async with asyncio.timeout(10):
                response = await async_get_clientsession(self.hass).post(
                    self.url, json={"text": text}, allow_redirects=False
                )
                async with response:
                    status = response.status
        except (TimeoutError, aiohttp.ClientError, ValueError) as err:
            raise HomeAssistantError(
                f"Could not reach Atlas's mailbox: {type(err).__name__}"
            ) from err
        if status not in (200, 201):
            raise HomeAssistantError(f"Atlas's mailbox answered HTTP {status}")
        self.sent_at = started
        self._notify()
        await self._async_save()

    async def async_receive(self, message: str) -> None:
        """Store a message from Atlas."""
        self.message = _clean(message)
        self.received_at = dt_util.utcnow()
        self._notify()
        await self._async_save()
