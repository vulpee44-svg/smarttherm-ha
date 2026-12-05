from datetime import timedelta
import logging
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .api import Account, CloudClient, CloudError, CloudAuthError, CloudTransportError
from .const import DOMAIN, MODE_DEMO, POLL_SECONDS, SOURCE_LIST
from .model import DemoDevice, ProtocolError

_LOGGER = logging.getLogger(__name__)
_READ_ERRORS = {
    "missing_from_online_list": "Thermostat absent from the returned online device list",
    "unconfirmed_display_flags": "The thermostat display settings changed; reconfigure to verify Celsius",
    "unknown_or_non_celsius_unit": "The thermostat did not report a supported Celsius configuration",
    "unexpected_device_type": "The selected thermostat reported a different device type",
    "duplicate_device_id": "The cloud returned a repeated thermostat identifier",
    "unknown_room_temperature": "The cloud did not supply a valid room measurement",
}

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
        self._retry_delay = POLL_SECONDS
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=None if self.demo else timedelta(seconds=POLL_SECONDS))

    async def _async_update_data(self):
        if self.demo:
            return self.simulation.state
        try:
            if self.list_type == "22":
                result = await self.client.type22_state(
                    self.account, self.device_id, self.list_display_signature
                )
            elif self.list_type:
                result = await self.client.list_room(
                    self.account, self.device_id, self.list_type, self.list_display_signature
                )
            else:
                result = await self.client.state(self.account, self.device_id)
        except CloudAuthError:
            raise ConfigEntryAuthFailed("Sign in again to the existing SmartTherm account") from None
        except CloudTransportError:
            delay = self._retry_delay
            self._retry_delay = min(delay * 2, 900)
            raise UpdateFailed("SmartTherm HTTPS read failed", retry_after=delay) from None
        except ProtocolError as err:
            self._retry_delay = POLL_SECONDS
            reason = _READ_ERRORS.get(str(err), "SmartTherm could not validate the cloud response")
            raise UpdateFailed(reason) from None
        except CloudError:
            raise UpdateFailed("SmartTherm secure read failed") from None
        self._retry_delay = POLL_SECONDS
        return result

    def demo_set_target(self, value):
        if not self.demo:
            raise ValueError("Real thermostat writes are disabled")
        self.async_set_updated_data(self.simulation.set_target(value))

    def demo_set_mode(self, mode):
        if not self.demo:
            raise ValueError("Real thermostat writes are disabled")
        self.async_set_updated_data(self.simulation.set_mode(mode))
