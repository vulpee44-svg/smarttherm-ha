from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
from .entity import SmartThermEntity

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    sensors = [("online", "Reported online")]
    if not coordinator.list_type or coordinator.list_type == "22":
        sensors.append(("heating", "Reported heating request"))
    async_add_entities([SmartThermBinarySensor(coordinator, entry, key, name) for key, name in sensors])

class SmartThermBinarySensor(SmartThermEntity, BinarySensorEntity):
    def __init__(self, coordinator, entry, key, name):
        super().__init__(coordinator, entry, key)
        self._key = key
        self._attr_name = name
        self._attr_device_class = BinarySensorDeviceClass.HEAT if key == "heating" else BinarySensorDeviceClass.CONNECTIVITY
    @property
    def available(self):
        if self._key == "online":
            return CoordinatorEntity.available.fget(self) and self.coordinator.data is not None
        return super().available and self.coordinator.data.heating is not None
    @property
    def is_on(self):
        return getattr(self.coordinator.data, self._key)

    @property
    def extra_state_attributes(self):
        if self._key == "heating" and self.coordinator.list_type == "22":
            return {"report_source": self.coordinator.data.settings_source, "smarttherm_field": self._key}
        return None
