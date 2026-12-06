"""Opt in to cloud writes for one explicitly identified Home Assistant device."""
import re
import secrets

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, cloud_unique_id
from .control import valid_target
from .control_transport import Device


def bound_source(hass, entry, local_id):
    """Only accept the registry device owned by this loaded, verified cloud entry."""
    if not isinstance(local_id, str) or not re.fullmatch(r"[a-f0-9]{32}", local_id):
        return None
    active = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if not active:
        return None
    source = active[0]
    device = dr.async_get(hass).async_get(local_id)
    if (device is None or entry.entry_id not in device.config_entries
            or (DOMAIN, entry.entry_id) not in device.identifiers
            or source.demo or source.list_type != "22" or not source.list_display_signature
            or entry.unique_id != cloud_unique_id(source.account.user_id, source.device_id)):
        return None
    return source


class ControlOptions(config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        entry = self.config_entry
        if entry.options.get("controls"):
            return self.async_show_menu(step_id="init", menu_options=["disable", "reconcile"])
        if any(e.data.get("source") == entry.entry_id for e in self.hass.config_entries.async_entries("smarttherm_controls")):
            return self.async_abort(reason="companion_active")
        active = self.hass.data.get(DOMAIN, {}).get(entry.entry_id)
        if not active or active[0].demo or active[0].list_type != "22":
            return self.async_abort(reason="unsupported_source")
        return await self.async_step_identify(user_input)

    async def async_step_identify(self, user_input=None):
        errors = {}
        if user_input is not None:
            local_id = user_input["ha_device_id"].strip().lower()
            source = bound_source(self.hass, self.config_entry, local_id)
            if source is not None:
                self._local_id = local_id
                self._binding = self.config_entry.unique_id
                self._installation = "-" + secrets.token_hex(6)
                return await self.async_step_verify()
            errors["ha_device_id"] = "wrong_device"
        return self.async_show_form(step_id="identify", data_schema=vol.Schema({
            vol.Required("ha_device_id"): str,
        }), errors=errors)

    async def async_step_verify(self, user_input=None):
        entry = self.config_entry
        source = bound_source(self.hass, entry, self._local_id)
        if source is None or entry.unique_id != self._binding:
            return self.async_abort(reason="unsupported_source")
        errors = {}
        if user_input is not None:
            try:
                device = Device(source, async_get_clientsession(self.hass), self._installation)
            except ValueError:
                return self.async_abort(reason="unsupported_source")
            status = await device.read(device.reference())
            expected = user_input["manual_target"]
            if (not valid_target(expected) or status is None or status.state.mode != "manual"
                    or status.state.target != expected):
                errors["manual_target"] = "reading_mismatch"
            elif bound_source(self.hass, entry, self._local_id) is not source:
                return self.async_abort(reason="unsupported_source")
            else:
                options = {**entry.options, "controls": {
                    "device": self._local_id, "binding": self._binding,
                    "installation": self._installation, "manual": expected,
                }}
                return self.async_create_entry(title="", data=options)
        return self.async_show_form(step_id="verify", data_schema=vol.Schema({
            vol.Required("manual_target"): vol.All(vol.Coerce(float), vol.Range(min=5, max=35)),
        }), errors=errors, description_placeholders={"name": source.device_name})

    async def async_step_disable(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data={k: v for k, v in self.config_entry.options.items() if k != "controls"})
        return self.async_show_form(step_id="disable", data_schema=vol.Schema({}))

    async def async_step_reconcile(self, user_input=None):
        active = self.hass.data.get(DOMAIN, {}).get(self.config_entry.entry_id)
        ctrl = getattr(active[0], "control_controller", None) if active else None
        if not ctrl or "pending" not in ctrl.memory:
            return self.async_abort(reason="nothing_pending")
        if user_input is not None:
            async with ctrl.lock:
                a = await ctrl.device.read(ctrl.device.reference())
                b = await ctrl.device.read(ctrl.device.reference())
                if a is None or b is None or (a.state.mode, a.state.target) != (b.state.mode, b.state.target):
                    return self.async_abort(reason="read_failed")
                ctrl.publish(b.state)
                ctrl.remember(b)
                ctrl.memory.pop("pending", None)
                await ctrl.save(dict(ctrl.memory))
            return self.async_abort(reason="reconciled")
        return self.async_show_form(step_id="reconcile", data_schema=vol.Schema({}))
