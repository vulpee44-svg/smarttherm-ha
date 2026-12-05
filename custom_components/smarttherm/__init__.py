"""SmartTherm integration; no network communication at import time."""
from __future__ import annotations
from .const import DOMAIN, MODE_DEMO

async def async_setup_entry(hass, entry):
    from homeassistant.const import Platform
    from .coordinator import SmartThermCoordinator
    coordinator = SmartThermCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    platforms = [Platform.SENSOR, Platform.BINARY_SENSOR]
    if entry.data["mode"] == MODE_DEMO:
        platforms.append(Platform.CLIMATE)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = (coordinator, platforms)
    try:
        await hass.config_entries.async_forward_entry_setups(entry, platforms)
    except Exception:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        raise
    return True

async def async_unload_entry(hass, entry):
    _, platforms = hass.data[DOMAIN][entry.entry_id]
    if await hass.config_entries.async_unload_platforms(entry, platforms):
        hass.data[DOMAIN].pop(entry.entry_id)
        return True
    return False
