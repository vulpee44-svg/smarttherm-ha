"""SmartTherm integration; no network communication at import time."""
from __future__ import annotations
from .api import CloudError
from .const import DOMAIN, MODE_DEMO, cloud_unique_id
from .model import ProtocolError, list_device_type


async def async_setup(hass, config):
    """Register the read-only, on-demand thermostat status check."""
    import voluptuous as vol
    from homeassistant.core import SupportsResponse
    from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
    from homeassistant.helpers import config_validation as cv
    from homeassistant.helpers.service import async_register_admin_service
    from .api import CloudAuthError

    async def check_status_replies(call):
        active = hass.data.get(DOMAIN, {}).get(call.data["config_entry_id"])
        if not active or active[0].list_type != "22" or active[0].demo:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="select_type22")
        coordinator, _ = active
        try:
            return await coordinator.client.check_status_replies(
                coordinator.account, coordinator.device_id, coordinator.list_display_signature
            )
        except CloudAuthError:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="check_auth") from None
        except (CloudError, ProtocolError):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="check_unavailable") from None

    async_register_admin_service(
        hass, DOMAIN, "check_status_replies", check_status_replies,
        schema=vol.Schema({vol.Required("config_entry_id"): cv.string}),
        supports_response=SupportsResponse.ONLY,
    )
    return True


async def async_setup_entry(hass, entry):
    from homeassistant.const import Platform
    from .coordinator import SmartThermCoordinator
    coordinator = SmartThermCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    platforms = [Platform.SENSOR, Platform.BINARY_SENSOR]
    if entry.data["mode"] == MODE_DEMO or entry.options.get("controls"):
        platforms.append(Platform.CLIMATE)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = (coordinator, platforms)
    try:
        await hass.config_entries.async_forward_entry_setups(entry, platforms)
    except Exception:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        raise
    if not coordinator.demo:
        account_id = entry.data["user_id"]
        first = next(c for c, _ in hass.data[DOMAIN].values()
                     if c.account is not None and c.account.user_id == account_id)
        if coordinator is first:
            entry.async_create_background_task(
                hass, _discover_account_devices(hass, entry, coordinator), "SmartTherm discovery"
            )
    return True


async def _discover_account_devices(hass, entry, coordinator):
    from homeassistant.config_entries import SOURCE_INTEGRATION_DISCOVERY

    try:
        devices = await coordinator.client.devices(coordinator.account)
    except (CloudError, ProtocolError):
        # Discovery is optional. The coordinator handles availability and reauthentication.
        return
    for device in devices:
        try:
            list_device_type(device.fields.get("device_type"))
        except ProtocolError:
            continue
        unique_id = cloud_unique_id(coordinator.account.user_id, device.device_id)
        if hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, unique_id):
            continue
        await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_INTEGRATION_DISCOVERY},
            data={"parent": entry.entry_id, "device_id": device.device_id, "name": device.name},
        )

async def async_unload_entry(hass, entry):
    _, platforms = hass.data[DOMAIN][entry.entry_id]
    if await hass.config_entries.async_unload_platforms(entry, platforms):
        hass.data[DOMAIN].pop(entry.entry_id)
        return True
    return False


async def async_remove_entry(hass, entry):
    """Discard locally remembered controls when the user removes the thermostat."""
    from homeassistant.helpers.storage import Store

    await Store(hass, 1, "smarttherm.controls." + entry.entry_id).async_remove()
