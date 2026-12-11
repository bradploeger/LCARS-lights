"""Config flow: manual setup by address, or automatic discovery via DHCP."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac

try:  # Home Assistant 2025.1+
    from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
except ImportError:  # pragma: no cover - older releases
    from homeassistant.components.dhcp import DhcpServiceInfo

from .api import LcarsApi, LcarsConnectionError, normalize_host
from .const import DOMAIN


class LcarsLightsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for LCARS Lights."""

    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None
        self._name: str | None = None

    async def _probe(self, host: str) -> dict[str, Any]:
        api = LcarsApi(async_get_clientsession(self.hass), host)
        state = await api.get_state()
        return state["info"]

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = normalize_host(user_input[CONF_HOST])
            try:
                info = await self._probe(host)
            except LcarsConnectionError:
                errors["base"] = "cannot_connect"
            else:
                if not info.get("mac"):
                    errors["base"] = "firmware_too_old"
                else:
                    await self.async_set_unique_id(format_mac(info["mac"]))
                    self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                    return self.async_create_entry(
                        title=info.get("hostname") or "LCARS Lights",
                        data={CONF_HOST: host},
                    )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """A Pico with an 'lcars*' hostname joined the network."""
        await self.async_set_unique_id(format_mac(discovery_info.macaddress))
        self._abort_if_unique_id_configured(updates={CONF_HOST: discovery_info.ip})
        try:
            info = await self._probe(discovery_info.ip)
        except LcarsConnectionError:
            return self.async_abort(reason="cannot_connect")
        self._host = discovery_info.ip
        self._name = info.get("hostname") or "LCARS Lights"
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=self._name, data={CONF_HOST: self._host})
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm",
            description_placeholders={"name": self._name, "host": self._host},
        )
