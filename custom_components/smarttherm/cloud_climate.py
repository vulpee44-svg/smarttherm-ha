"""Native climate controls for a user-selected SmartTherm cloud entry."""
import asyncio
from homeassistant.core import callback
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACAction, HVACMode
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from .entity import SmartThermEntity
from .control_options import bound_source
from .control_transport import Device

from .control import ControlError, Controller, valid_target


async def async_cloud_climate(hass, entry, source):
    config = entry.options["controls"]
    def is_bound():
        return (entry.unique_id == config.get("binding") and entry.options.get("controls") == config
                and bound_source(hass, entry, config.get("device")) is source)
    if not is_bound():
        return None
    device = Device(source, async_get_clientsession(hass), config["installation"], is_bound)
    store = Store(hass, 1, "smarttherm.controls." + entry.entry_id)
    memory = await store.async_load() or {}
    if memory.get("binding") != entry.unique_id:
        memory = {"binding": entry.unique_id}
    if memory.get("installation") != config["installation"]:
        memory.update(installation=config["installation"], manual=config["manual"])
    ctrl = Controller(device, memory, store.async_save, source.async_set_updated_data)
    source.control_controller = ctrl
    return CloudThermostat(source, entry, ctrl, store)


class CloudThermostat(SmartThermEntity, ClimateEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "cloud_thermostat"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 5.0
    _attr_max_temp = 35.0
    _attr_target_temperature_step = 0.5
    _attr_hvac_modes = [HVACMode.AUTO, HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = (ClimateEntityFeature.TARGET_TEMPERATURE |
                                ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF)
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, source, entry, controller, store):
        super().__init__(source, entry, "type22_controls")
        self.controller = controller
        self._store = store
        self._entry = entry
        self._follow = None

    @callback
    def _handle_coordinator_update(self):
        data = self.coordinator.data
        if (self.available and data.mode == "manual" and data.settings_source == "device_status"
                and valid_target(data.target) and self.controller.memory.get("manual") != data.target):
            self.controller.memory["manual"] = data.target
            self._store.async_delay_save(lambda: dict(self.controller.memory), 1)
        super()._handle_coordinator_update()

    async def async_will_remove_from_hass(self):
        if self._follow:
            self._follow.cancel()
            await asyncio.gather(self._follow, return_exceptions=True)
        await super().async_will_remove_from_hass()

    @property
    def available(self):
        data = self.coordinator.data
        return (super().available and self.controller.device.is_bound()
                and data is not None and data.online and data.mode in {"manual", "temporary_manual", "schedule", "off"})

    @property
    def native_current_temperature(self):
        return self.coordinator.data.room

    @property
    def native_target_temperature(self):
        return self.coordinator.data.target

    if not hasattr(ClimateEntity, "native_temperature_unit"):
        _attr_temperature_unit = _attr_native_temperature_unit
        current_temperature = native_current_temperature
        target_temperature = native_target_temperature

    @property
    def hvac_mode(self):
        return {"manual": HVACMode.HEAT, "temporary_manual": HVACMode.AUTO,
                "schedule": HVACMode.AUTO, "off": HVACMode.OFF}.get(self.coordinator.data.mode)

    @property
    def hvac_action(self):
        data = self.coordinator.data
        if data.heating is None:
            return None
        if data.heating:
            return HVACAction.HEATING
        return HVACAction.OFF if data.mode == "off" else HVACAction.IDLE

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        return {"smarttherm_field": "controls", "reported_mode": data.mode,
                "target_celsius": data.target, "command_pending": "pending" in self.controller.memory}

    async def _apply(self, change, value):
        try:
            if not self.available:
                raise ControlError("Termostatul verificat este indisponibil.")
            expected_mode, expected_target = self.coordinator.data.mode, self.coordinator.data.target
            if self._follow is not None:
                self._follow.cancel()
                await asyncio.gather(self._follow, return_exceptions=True)
                self._follow = None
            mode = await self.controller.apply(change, value, expected_mode, expected_target)
            if mode == "schedule":
                self._follow = self._entry.async_create_background_task(self.hass,
                    self.controller.follow_schedule(self.controller.device.is_bound), "SmartTherm schedule readback")
        except ControlError as err:
            raise HomeAssistantError(str(err)) from None
        finally:
            self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode):
        await self._apply("mode", {HVACMode.AUTO: "schedule", HVACMode.HEAT: "manual", HVACMode.OFF: "off"}[hvac_mode])

    async def async_set_temperature(self, **kwargs):
        if kwargs.get("hvac_mode") is not None:
            raise HomeAssistantError("Schimbă modul și temperatura separat.")
        await self._apply("temperature", kwargs.get(ATTR_TEMPERATURE))

    async def async_turn_on(self):
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self):
        await self.async_set_hvac_mode(HVACMode.OFF)
