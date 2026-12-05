from datetime import timedelta
import logging
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .api import Account, CloudClient, CloudError, CloudAuthError
from .const import DOMAIN, MODE_DEMO, POLL_SECONDS, SOURCE_LIST
from .model import DemoDevice, ProtocolError

_LOGGER = logging.getLogger(__name__)

class SmartThermCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        self.demo = entry.data["mode"] == MODE_DEMO
        self.simulation = DemoDevice() if self.demo else None
        self.client = None if self.demo else CloudClient(async_get_clientsession(hass))
        self.account = None if self.demo else Account(entry.data["user_id"], entry.data["token"])
        self.device_id = "demo" if self.demo else entry.data["device_id"]
        self.device_name = "SmartTherm DEMO" if self.demo else entry.data["name"]
        self.list_type = entry.data["list_device_type"] if entry.data.get("source") == SOURCE_LIST else None
        self.list_display_signature = entry.data.get("list_display_signature")
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=None if self.demo else timedelta(seconds=POLL_SECONDS))

    async def _async_update_data(self):
        if self.demo:
            return self.simulation.state
        try:
            if self.list_type:
                return await self.client.list_room(
                    self.account, self.device_id, self.list_type, self.list_display_signature
                )
            return await self.client.state(self.account, self.device_id)
        except CloudAuthError:
            raise ConfigEntryAuthFailed("SmartTherm authentication rejected; remove and re-add the entry") from None
        except (CloudError, ProtocolError):
            raise UpdateFailed("SmartTherm secure read or response validation failed") from None

    def demo_set_target(self, value):
        if not self.demo:
            raise ValueError("Real thermostat writes are disabled")
        self.async_set_updated_data(self.simulation.set_target(value))

    def demo_set_mode(self, mode):
        if not self.demo:
            raise ValueError("Real thermostat writes are disabled")
        self.async_set_updated_data(self.simulation.set_mode(mode))
