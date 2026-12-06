"""Native climate entities for DEMO and explicitly enrolled cloud devices."""
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode, HVACAction
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError
from .entity import SmartThermEntity
from .const import DOMAIN, MIN_TEMP, MAX_TEMP, STEP

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    if coordinator.demo:
        async_add_entities([SmartThermClimate(coordinator, entry)])
    elif entry.options.get("controls"):
        from .cloud_climate import async_cloud_climate
        thermostat = await async_cloud_climate(hass, entry, coordinator)
        if thermostat is not None:
            async_add_entities([thermostat])

class SmartThermClimate(SmartThermEntity, ClimateEntity):
    _attr_name = "Thermostat DEMO"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = MIN_TEMP
    _attr_max_temp = MAX_TEMP
    _attr_target_temperature_step = STEP
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT, HVACMode.AUTO]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
    _enable_turn_on_off_backwards_compatibility = False
    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry, "climate_demo")
    @property
    def native_current_temperature(self):
        return self.coordinator.data.room
    @property
    def native_target_temperature(self):
        return self.coordinator.data.target

    if not hasattr(ClimateEntity, "native_temperature_unit"):
        # Older Core versions use the original ClimateEntity property names.
        _attr_temperature_unit = _attr_native_temperature_unit
        current_temperature = native_current_temperature
        target_temperature = native_target_temperature

    @property
    def hvac_mode(self):
        return {"off": HVACMode.OFF, "manual": HVACMode.HEAT, "schedule": HVACMode.AUTO}[self.coordinator.data.mode]
    @property
    def hvac_action(self):
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        return HVACAction.HEATING if self.coordinator.data.heating else HVACAction.IDLE
    async def async_set_hvac_mode(self, hvac_mode):
        try:
            self.coordinator.demo_set_mode({HVACMode.OFF: "off", HVACMode.HEAT: "manual", HVACMode.AUTO: "schedule"}[hvac_mode])
        except (KeyError, ValueError):
            raise HomeAssistantError("Unsupported DEMO mode") from None
    async def async_set_temperature(self, **kwargs):
        if ATTR_TEMPERATURE not in kwargs:
            raise HomeAssistantError("Missing temperature")
        try:
            self.coordinator.demo_set_target(kwargs[ATTR_TEMPERATURE])
        except ValueError:
            raise HomeAssistantError("Temperature must be 5–35 °C in 0.5 °C steps") from None
    async def async_turn_on(self):
        await self.async_set_hvac_mode(HVACMode.HEAT)
    async def async_turn_off(self):
        await self.async_set_hvac_mode(HVACMode.OFF)
