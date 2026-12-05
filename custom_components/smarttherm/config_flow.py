"""UI setup: local simulation or explicitly chosen experimental secure login."""
from __future__ import annotations
import hashlib
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .api import CloudClient, CloudError, CloudAuthError
from .const import DOMAIN, MODE_DEMO, MODE_CLOUD
from .model import ProtocolError

class SmartThermConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    _account = None
    _devices = None

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            if user_input["mode"] == MODE_DEMO:
                await self.async_set_unique_id("smarttherm-demo")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="SmartTherm DEMO", data={"mode": MODE_DEMO})
            return await self.async_step_login()
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("mode", default=MODE_DEMO): vol.In({MODE_DEMO: "DEMO — no real device", MODE_CLOUD: "Cloud — experimental read-only"}),
        }))

    async def async_step_login(self, user_input=None):
        errors = {}
        if user_input is not None:
            client = CloudClient(async_get_clientsession(self.hass))
            try:
                self._account = await client.login(user_input["email"].strip(), user_input["password"])
                self._devices = await client.devices(self._account)
                if not self._devices:
                    self._account = None
                    return self.async_abort(reason="no_devices")
                return await self.async_step_device()
            except CloudAuthError:
                errors["base"] = "invalid_auth"
            except CloudError:
                errors["base"] = "cannot_connect"
            except ProtocolError:
                errors["base"] = "unsupported_protocol"
            self._account = None
            self._devices = None
        return self.async_show_form(step_id="login", errors=errors, data_schema=vol.Schema({
            vol.Required("email"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)),
            vol.Required("password"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
        }))

    async def async_step_device(self, user_input=None):
        if self._account is None or not self._devices:
            return self.async_abort(reason="no_devices")
        errors = {}
        if user_input is not None:
            chosen = next((d for d in self._devices if d.device_id == user_input["device_id"]), None)
            if chosen is None:
                return self.async_abort(reason="no_devices")
            client = CloudClient(async_get_clientsession(self.hass))
            try:
                await client.state(self._account, chosen.device_id)
            except CloudAuthError:
                return self.async_abort(reason="authentication_expired")
            except CloudError:
                errors["base"] = "cannot_connect"
            except ProtocolError:
                errors["base"] = "unsupported_protocol"
            else:
                key = hashlib.sha256(f"{self._account.user_id}:{chosen.device_id}".encode()).hexdigest()
                await self.async_set_unique_id(key)
                self._abort_if_unique_id_configured()
                data = {"mode": MODE_CLOUD, "user_id": self._account.user_id,
                        "token": self._account.token, "device_id": chosen.device_id, "name": chosen.name}
                self._account = None
                self._devices = None
                return self.async_create_entry(title=chosen.name + " (read-only)", data=data)
        # Names only in the label; identifier is the selection value.
        choices = {d.device_id: f"{d.name} [{i+1}]" for i, d in enumerate(self._devices)}
        return self.async_show_form(step_id="device", errors=errors, data_schema=vol.Schema({vol.Required("device_id"): vol.In(choices)}))
