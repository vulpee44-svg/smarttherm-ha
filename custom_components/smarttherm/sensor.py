from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfTemperature
from .const import DOMAIN
from .entity import SmartThermEntity

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    sensors = [("room", "Room temperature")]
    if not coordinator.list_type:
        sensors.extend([("target", "Reported target temperature"), ("mode", "Operating mode")])
    async_add_entities([SmartThermSensor(coordinator, entry, key, name) for key, name in sensors])

class SmartThermSensor(SmartThermEntity, SensorEntity):
    def __init__(self, coordinator, entry, key, name):
        super().__init__(coordinator, entry, key)
        self._key = key
        self._attr_name = name
        if key in ("room", "target"):
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
            if key == "room":
                self._attr_state_class = SensorStateClass.MEASUREMENT
    @property
    def native_value(self):
        return getattr(self.coordinator.data, self._key)
