"""Use real Home Assistant config flows, registries, services and coordinator scheduling."""
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.smarttherm.api import CloudClient, CloudTransportError
from custom_components.smarttherm.const import DOMAIN, MODE_CLOUD, MODE_DEMO, SOURCE_LIST, cloud_unique_id
from custom_components.smarttherm.model import type22_display_signature
from custom_components.smarttherm.control_transport import Device, Snapshot
from custom_components.smarttherm.model import State


pytestmark = [pytest.mark.asyncio, pytest.mark.usefixtures("enable_custom_integrations")]


def row(device_id="alpha", flags="synthetic-A"):
    return {"device_id": device_id, "device_type": "22", "device_name": "Test " + device_id,
            "disOnOff": flags, "inside_temparature": "223", "online": True}


def cloud_entry(hass, device_id="alpha", account="example-account"):
    device = row(device_id)
    entry = MockConfigEntry(
        domain=DOMAIN, title="Test thermostat", unique_id=cloud_unique_id(account, device_id),
        data={"mode": MODE_CLOUD, "user_id": account, "token": "synthetic-old", "device_id": device_id,
              "name": device["device_name"], "source": SOURCE_LIST, "list_device_type": "22",
              "list_display_signature": type22_display_signature(device)},
    )
    entry.add_to_hass(hass)
    return entry


def entities(hass, entry):
    registry = er.async_get(hass)
    return {item.unique_id.removeprefix(entry.entry_id + "_"): item.entity_id
            for item in er.async_entries_for_config_entry(registry, entry.entry_id)}


class FixtureCloud:
    def __init__(self):
        self.devices = [row()]
        self.login_user = "example-account"
        self.error = None
        self.endpoints = []

    async def request(self, endpoint, data):
        self.endpoints.append(endpoint)
        if self.error:
            raise self.error
        if endpoint == "login":
            return {"user": {"id": self.login_user, "token": "synthetic-new"}}
        if endpoint == "getDeviceListNew":
            return {"devices": self.devices}
        if endpoint == "getDeviceStatus":
            return "##05?"
        raise AssertionError("Unexpected endpoint")


@pytest.fixture
def cloud():
    fixture = FixtureCloud()
    with patch.object(CloudClient, "_post", side_effect=fixture.request):
        yield fixture


async def test_demo_normal_flow_and_native_services(hass, cloud):
    setup = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(setup["flow_id"], {"mode": MODE_DEMO})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    ids = entities(hass, result["result"])
    assert len(ids) == 6
    climate = ids["climate_demo"]
    assert hass.states.get(climate).attributes["current_temperature"] == 18.5
    await hass.services.async_call("climate", "set_temperature",
                                   {"entity_id": climate, "temperature": 23.5}, blocking=True)
    await hass.services.async_call("climate", "set_hvac_mode",
                                   {"entity_id": climate, "hvac_mode": "off"}, blocking=True)
    assert hass.states.get(climate).state == "off"
    assert float(hass.states.get(ids["target"]).state) == 23.5
    assert cloud.endpoints == []


async def test_status_check_action_returns_counts_without_changing_entities(hass, cloud):
    entry = cloud_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    before = entities(hass, entry)
    cloud.endpoints.clear()
    result = await hass.services.async_call(
        DOMAIN, "check_status_replies", {"config_entry_id": entry.entry_id},
        blocking=True, return_response=True,
    )
    assert result == {"requests_sent": 2, "valid_status_replies": 0, "matching_request_ids": 0,
                      "repeated_reply_id": None, "transport_errors": 0}
    assert cloud.endpoints == ["getDeviceListNew", "getDeviceStatus", "getDeviceStatus"]
    assert entities(hass, entry) == before
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "check_status_replies", {"config_entry_id": "unloaded"},
                                       blocking=True, return_response=True)


async def test_demo_plus_minus_and_all_three_modes_are_local(hass, cloud):
    entry = MockConfigEntry(domain=DOMAIN, title="Simulation", data={"mode": MODE_DEMO})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    climate = entities(hass, entry)["climate_demo"]
    initial = hass.states.get(climate).attributes["temperature"]
    for target in (initial + 0.5, initial):
        await hass.services.async_call("climate", "set_temperature",
                                       {"entity_id": climate, "temperature": target}, blocking=True)
        assert hass.states.get(climate).attributes["temperature"] == target
    for mode in ("auto", "off", "heat"):
        await hass.services.async_call("climate", "set_hvac_mode",
                                       {"entity_id": climate, "hvac_mode": mode}, blocking=True)
        assert hass.states.get(climate).state == mode
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "check_status_replies", {"config_entry_id": entry.entry_id},
                                       blocking=True, return_response=True)
    assert cloud.endpoints == []


async def test_cloud_registry_and_reconfirmation_keep_entity_history(hass, cloud):
    entry = cloud_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ids = entities(hass, entry)
    assert set(ids) == {"online", "room", "mode", "target", "heating"}
    assert float(hass.states.get(ids["room"]).state) == 22.3
    cloud.devices[0]["disOnOff"] = "synthetic-B"
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    await coordinator.async_refresh()
    assert hass.states.get(ids["room"]).state == "unavailable"
    ctx = {"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    flow = await hass.config_entries.flow.async_init(DOMAIN, context=ctx)
    mismatch = await hass.config_entries.flow.async_configure(flow["flow_id"], {"room_temperature": 21.3})
    assert mismatch["errors"]["base"] == "room_mismatch"
    assert entry.data["list_display_signature"] == type22_display_signature(row())
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {"room_temperature": 22.3})
    assert done["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data["list_display_signature"] == type22_display_signature(cloud.devices[0])
    assert entities(hass, entry) == ids
    assert float(hass.states.get(ids["room"]).state) == 22.3


async def test_reauthentication_rejects_other_account_and_updates_only_matching_entries(hass, cloud):
    entry = cloud_entry(hass)
    sibling = cloud_entry(hass, "bravo")
    unrelated = cloud_entry(hass, "other", account="different-account")
    cloud.devices.append(row("bravo"))
    assert await hass.config_entries.async_setup(entry.entry_id)
    ctx = {"source": config_entries.SOURCE_REAUTH, "entry_id": entry.entry_id}
    flow = await hass.config_entries.flow.async_init(DOMAIN, context=ctx, data=dict(entry.data))
    form = {"email": "fixture@example.invalid", "password": "synthetic-password"}
    cloud.login_user = "different-account"
    fail = await hass.config_entries.flow.async_configure(flow["flow_id"], form)
    assert fail["errors"]["base"] == "wrong_account"
    assert entry.data["token"] == "synthetic-old"
    cloud.login_user = "example-account"
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], form)
    assert done["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert entry.data["token"] == sibling.data["token"] == "synthetic-new"
    assert unrelated.data["token"] == "synthetic-old"
    assert not ({"email", "password"} & entry.data.keys())


async def test_reconnect_delay_is_bounded_and_resets_after_success(hass, cloud):
    entry = cloud_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    cloud.error = CloudTransportError("secure_connection_failed")
    for delay in (60, 120, 240, 480, 900, 900):
        with pytest.raises(UpdateFailed) as exc:
            await coordinator._async_update_data()
        assert exc.value.retry_after == delay
    cloud.error = None
    assert (await coordinator._async_update_data()).room == 22.3
    cloud.error = CloudTransportError("secure_connection_failed")
    with pytest.raises(UpdateFailed) as exc:
        await coordinator._async_update_data()
    assert exc.value.retry_after == 60


async def test_app_changes_are_read_into_existing_entities_without_climate_services(hass, cloud):
    entry = cloud_entry(hass)
    cloud.devices[0].update(work_mode="5", current_temprature="235", autoTemp="185", th_work="1")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ids = entities(hass, entry)
    assert not any(entity.startswith("climate.") for entity in ids.values())
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    assert hass.states.get(ids["mode"]).state == "manual"
    assert float(hass.states.get(ids["target"]).state) == 23.5
    assert hass.states.get(ids["heating"]).state == "on"
    cloud.devices[0].update(work_mode="0", th_work="0")
    await coordinator.async_refresh()
    assert hass.states.get(ids["mode"]).state == "schedule"
    assert float(hass.states.get(ids["target"]).state) == 18.5
    cloud.devices[0].update(work_mode="4")
    await coordinator.async_refresh()
    assert hass.states.get(ids["mode"]).state == "off"
    assert hass.states.get(ids["target"]).state == "unknown"
    assert hass.states.get(ids["heating"]).state == "off"
    assert set(cloud.endpoints) == {"getDeviceListNew", "getDeviceStatus"}


async def test_other_account_devices_discovered_without_another_login(hass, cloud):
    entry = cloud_entry(hass)
    cloud.devices += [row("bravo"), {**row("unknown"), "device_type": "81"}]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    flow = flows[0]
    assert flow["step_id"] == "confirm_discovery"
    confirm = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert confirm["step_id"] == "confirm_room"
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {"room_temperature": 22.3})
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert set(entities(hass, done["result"])) == {"room", "online", "mode", "target", "heating"}
    assert done["result"].unique_id == cloud_unique_id("example-account", "bravo")
    assert "login" not in cloud.endpoints


async def test_controls_require_own_registry_device_and_current_manual_target(hass, cloud):
    entry = cloud_entry(hass, account="42")
    other = cloud_entry(hass, "bravo", account="42")
    cloud.devices.append(row("bravo"))
    cloud.devices[0].update(work_mode="5", current_temprature="205", autoTemp="180", th_work="0")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    if other.state is config_entries.ConfigEntryState.NOT_LOADED:
        assert await hass.config_entries.async_setup(other.entry_id)
    registry = dr.async_get(hass)
    own_id = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)}).id
    other_id = registry.async_get_device(identifiers={(DOMAIN, other.entry_id)}).id
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["step_id"] == "identify"
    configure = hass.config_entries.options.async_configure
    for incorrect in (other_id, "climate.example", "0" * 32):
        form = await configure(flow["flow_id"], {"ha_device_id": incorrect})
        assert form["errors"] == {"ha_device_id": "wrong_device"}
    form = await configure(flow["flow_id"], {"ha_device_id": own_id})
    assert form["step_id"] == "verify"
    reading = Snapshot(State(17.2, 20.5, "manual", False, True, "device_status"), "1234", 20.5, 18)
    with patch.object(Device, "read", new=AsyncMock(return_value=reading)), patch.object(Device, "send") as send:
        form = await configure(flow["flow_id"], {"manual_target": 19.5})
        assert form["errors"] == {"manual_target": "reading_mismatch"}
        done = await configure(flow["flow_id"], {"manual_target": 20.5})
        assert done["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert entry.options["controls"]["device"] == own_id
        assert "controls" not in other.options
        climate_id = entities(hass, entry)["type22_controls"]
        assert hass.states.get(climate_id).attributes["hvac_modes"] == ["auto", "heat", "off"]
        assert "type22_controls" not in entities(hass, other)
        send.assert_not_called()
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    confirm = await configure(flow["flow_id"], {"next_step_id": "disable"})
    assert confirm["step_id"] == "disable"
    await configure(flow["flow_id"], {})
    await hass.async_block_till_done()
    assert "controls" not in entry.options
