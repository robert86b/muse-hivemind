"""Set up from the UI. The only setting is the mailbox address."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers import config_validation as cv

from .const import CONF_URL, DEFAULT_URL, DOMAIN


class HivemindConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow: add, or reconfigure the address."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self._form("user", user_input, DEFAULT_URL)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self._form(
            "reconfigure", user_input, self._get_reconfigure_entry().data[CONF_URL]
        )

    def _form(
        self, step: str, user_input: dict[str, Any] | None, current: str
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip()
            try:
                cv.url(url)
            except vol.Invalid:
                errors[CONF_URL] = "invalid_url"
            else:
                if step == "reconfigure":
                    return self.async_update_reload_and_abort(
                        self._get_reconfigure_entry(), data={CONF_URL: url}
                    )
                return self.async_create_entry(
                    title="Muse Hivemind", data={CONF_URL: url}
                )
            current = url
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema({vol.Required(CONF_URL, default=current): str}),
            errors=errors,
        )
