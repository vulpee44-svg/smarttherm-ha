"""UI setup: local simulation or explicitly chosen experimental secure login."""
from __future__ import annotations
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .api import Account, CloudClient, CloudError, CloudAuthError
from .const import DOMAIN, MODE_DEMO, MODE_CLOUD, SOURCE_LIST, cloud_unique_id
from .model import ProtocolError, decode_list_room, decode_state, list_device_type, type22_display_signature
from .protocol import response_format

LOGIN_SCHEMA = vol.Schema({
    vol.Required("email"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)),
    vol.Required("password"): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
})
ROOM_SCHEMA = vol.Schema({
    vol.Required("room_temperature"): selector.NumberSelector(selector.NumberSelectorConfig(
        min=-40, max=80, step=0.1, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="°C")),
})

class SmartThermConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        from .control_options import ControlOptions
        return ControlOptions()
    _account = None
    _devices = None
    _chosen = None
    _status_format = ""
    _display_signature = None

    async def async_step_integration_discovery(self, discovery_info):
        parent = self.hass.config_entries.async_get_entry(discovery_info["parent"])
        if parent is None or parent.domain != DOMAIN or parent.data.get("mode") != MODE_CLOUD:
            return self.async_abort(reason="account_unavailable")
        self._parent_id = parent.entry_id
        self._discovered_id = discovery_info["device_id"]
        await self.async_set_unique_id(cloud_unique_id(parent.data["user_id"], self._discovered_id))
        self._abort_if_unique_id_configured()
        self.context["title_placeholders"] = {"name": discovery_info["name"]}
        return await self.async_step_confirm_discovery()

    async def async_step_confirm_discovery(self, user_input=None):
        errors = {}
        if user_input is not None:
            parent = self.hass.config_entries.async_get_entry(self._parent_id)
            if parent is None or parent.disabled_by is not None:
                return self.async_abort(reason="account_unavailable")
            client = CloudClient(async_get_clientsession(self.hass))
            self._account = Account(parent.data["user_id"], parent.data["token"])
            try:
                device = await client.device(self._account, self._discovered_id)
            except CloudAuthError:
                parent.async_start_reauth(self.hass)
                return self.async_abort(reason="authentication_expired")
            except CloudError:
                errors["base"] = "cannot_connect"
            except ProtocolError:
                return self.async_abort(reason="list_unavailable")
            else:
                self._devices = [device]
                return await self.async_step_device({"device_id": device.device_id})
        return self.async_show_form(step_id="confirm_discovery", data_schema=vol.Schema({}),
                                   errors=errors, description_placeholders=self.context["title_placeholders"])

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            if user_input["mode"] == MODE_DEMO:
                await self.async_set_unique_id("smarttherm-demo")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="SmartTherm DEMO", data={"mode": MODE_DEMO})
            return await self.async_step_login()
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("mode", default=MODE_DEMO): vol.In({MODE_DEMO: "DEMO", MODE_CLOUD: "Cloud"}),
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
        return self.async_show_form(step_id="login", errors=errors, data_schema=LOGIN_SCHEMA)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        entry = self._get_reauth_entry()
        errors = {}
        if entry.data.get("mode") != MODE_CLOUD:
            return self.async_abort(reason="not_cloud_entry")
        if user_input is not None:
            client = CloudClient(async_get_clientsession(self.hass))
            try:
                account = await client.login(user_input["email"].strip(), user_input["password"])
            except CloudAuthError:
                errors["base"] = "invalid_auth"
            except CloudError:
                errors["base"] = "cannot_connect"
            except ProtocolError:
                errors["base"] = "unsupported_protocol"
            else:
                if account.user_id == str(entry.data["user_id"]):
                    for other in self.hass.config_entries.async_entries(DOMAIN):
                        if (other.entry_id != entry.entry_id and other.data.get("mode") == MODE_CLOUD
                                and other.data.get("user_id") == account.user_id
                                and other.data.get("token") != account.token):
                            self.hass.config_entries.async_update_entry(
                                other, data={**other.data, "token": account.token}
                            )
                            if other.disabled_by is None:
                                self.hass.config_entries.async_schedule_reload(other.entry_id)
                    return self.async_update_reload_and_abort(entry, data_updates={"token": account.token})
                errors["base"] = "wrong_account"
        return self.async_show_form(step_id="reauth_confirm", errors=errors, data_schema=LOGIN_SCHEMA)

    async def async_step_reconfigure(self, user_input=None):
        entry = self._get_reconfigure_entry()
        data = entry.data
        if data.get("mode") != MODE_CLOUD or data.get("source") != SOURCE_LIST:
            return self.async_abort(reason="no_list_source")
        errors = {}
        if user_input is not None:
            client = CloudClient(async_get_clientsession(self.hass))
            account = Account(data["user_id"], data["token"])
            try:
                device = await client.device(account, data["device_id"])
                device_type = data["list_device_type"]
                signature = type22_display_signature(device.fields) if device_type == "22" else None
                reading = decode_list_room(device.fields, device_type, signature)
            except CloudAuthError:
                self.hass.loop.call_soon(entry.async_start_reauth, self.hass)
                return self.async_abort(reason="authentication_expired")
            except CloudError:
                errors["base"] = "cannot_connect"
            except ProtocolError:
                errors["base"] = "unverified_reading"
            else:
                if not reading.online:
                    errors["base"] = "unverified_reading"
                elif reading.matches_room_celsius(user_input["room_temperature"]):
                    updates = {"list_display_signature": signature} if signature is not None else {}
                    return self.async_update_reload_and_abort(entry, data_updates=updates)
                else:
                    errors["base"] = "room_mismatch"
        return self.async_show_form(step_id="reconfigure", data_schema=ROOM_SCHEMA, errors=errors)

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
                status = await client.status_payload(self._account, chosen.device_id)
            except CloudAuthError:
                return self.async_abort(reason="authentication_expired")
            except CloudError:
                errors["base"] = "cannot_connect"
            except ProtocolError:
                errors["base"] = "unsupported_protocol"
            else:
                self._chosen = chosen
                self._status_format = response_format(status)
                try:
                    decode_state(status, chosen.device_id)
                except ProtocolError:
                    return await self._check_list_source(status)
                return await self._finish_device({})
        # Names only in the label; identifier is the selection value.
        choices = {d.device_id: f"{d.name} [{i+1}]" for i, d in enumerate(self._devices)}
        return self.async_show_form(step_id="device", errors=errors, data_schema=vol.Schema({vol.Required("device_id"): vol.In(choices)}))

    def _format_details(self):
        return {"status_format": self._status_format, "list_format": self._chosen.format_summary}

    async def _check_list_source(self, status):
        # A conflicting identity or an explicit, unvalidated state must stop setup.
        if isinstance(status, dict) and "device_id" in status:
            if (str(status["device_id"]) != self._chosen.device_id
                    or {"inside_temparature", "disOnOff", "work_mode", "online"}.intersection(status)):
                return self.async_abort(reason="unknown_format", description_placeholders=self._format_details())
        try:
            device_type = list_device_type(self._chosen.fields.get("device_type"))
            self._display_signature = type22_display_signature(self._chosen.fields) if device_type == "22" else None
            reading = decode_list_room(self._chosen.fields, device_type, self._display_signature)
        except ProtocolError:
            return self.async_abort(reason="unknown_format", description_placeholders=self._format_details())
        if not reading.online:
            return self.async_abort(reason="not_online")
        return await self.async_step_confirm_room()

    async def async_step_confirm_room(self, user_input=None):
        """Check the room reading against the app before using this source."""
        errors = {}
        if user_input is not None:
            client = CloudClient(async_get_clientsession(self.hass))
            device_type = list_device_type(self._chosen.fields["device_type"])
            try:
                reading = await client.list_room(
                    self._account, self._chosen.device_id, device_type, self._display_signature
                )
            except CloudAuthError:
                return self.async_abort(reason="authentication_expired")
            except CloudError:
                errors["base"] = "cannot_connect"
            except ProtocolError:
                return self.async_abort(reason="list_unavailable")
            else:
                if not reading.online:
                    return self.async_abort(reason="not_online")
                if reading.matches_room_celsius(user_input["room_temperature"]):
                    source_data = {"source": SOURCE_LIST, "list_device_type": device_type}
                    if self._display_signature is not None:
                        source_data["list_display_signature"] = self._display_signature
                    return await self._finish_device(source_data)
                errors["base"] = "room_mismatch"
        return self.async_show_form(
            step_id="confirm_room", errors=errors, description_placeholders=self._format_details(),
            data_schema=ROOM_SCHEMA,
        )

    async def _finish_device(self, source_data):
        chosen = self._chosen
        key = cloud_unique_id(self._account.user_id, chosen.device_id)
        await self.async_set_unique_id(key)
        self._abort_if_unique_id_configured()
        data = {"mode": MODE_CLOUD, "user_id": self._account.user_id, "token": self._account.token,
                "device_id": chosen.device_id, "name": chosen.name, **source_data}
        self._account = self._devices = self._chosen = None
        return self.async_create_entry(title=chosen.name + " (read-only)", data=data)
