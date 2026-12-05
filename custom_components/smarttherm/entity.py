from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN

class SmartThermEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    def __init__(self, coordinator, entry, suffix):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{suffix}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)},
            name=coordinator.device_name, manufacturer="OCSTAT (unverified integration)",
            model="Simulation" if coordinator.demo else "SmartTherm")

    @property
    def available(self):
        return super().available and self.coordinator.data is not None and self.coordinator.data.online
