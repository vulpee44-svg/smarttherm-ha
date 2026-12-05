"""Fictional type 22 thermostat states, with no vendor credentials or physical device."""
import hashlib
import unittest
from unittest.mock import AsyncMock

from custom_components.smarttherm.api import Account, CloudAuthError, CloudClient, CloudTransportError
from custom_components.smarttherm.model import ProtocolError, decode_list_room, type22_display_signature


DEVICE = "DemoDevice22"
ROW = {"device_id": DEVICE, "device_type": "22", "online": True, "inside_temparature": "217",
       "disOnOff": "01", "work_mode": "5", "current_temprature": "235", "autoTemp": "195",
       "th_work": "1"}


def base_frame(device=DEVICE, mode="5", demand="1", manual="2B", schedule="26", flags="01"):
    # Synthetic fields in the documented base-state envelope. All unused slots are fictional.
    return "##3CL" + device + mode + demand + manual + "0" * 15 + schedule + flags + "0" * 20


class Type22SettingsTests(unittest.IsolatedAsyncioTestCase):
    async def read(self, payload, row=ROW):
        self.client = CloudClient(None)
        self.client._post = AsyncMock(side_effect=[{"devices": [row]}, payload])
        return await self.client.type22_state(Account("fixture", "fixture-token"), DEVICE,
                                              type22_display_signature(row))

    async def test_base_frame_manual_uses_current_and_separate_room(self):
        result = await self.read(base_frame())
        self.assertEqual((result.room, result.target, result.mode, result.heating, result.settings_source),
                         (21.7, 21.5, "manual", True, "device_status"))
        self.assertEqual([call.args[0] for call in self.client._post.await_args_list],
                         ["getDeviceListNew", "getDeviceStatus"])

    async def test_program_uses_scheduled_target_even_when_manual_differs(self):
        result = await self.read(base_frame(mode="0", demand="0"))
        self.assertEqual((result.target, result.mode, result.heating), (19.0, "schedule", False))

    async def test_off_does_not_invent_a_setpoint(self):
        result = await self.read(base_frame(mode="4", demand="0"))
        self.assertEqual((result.target, result.mode), (None, "off"))

    async def test_type_specific_modes_and_boost_overlays(self):
        for code, mode in {"1":"temporary_manual", "2":"all_day", "3":"boost", "6":"holiday",
                           "7":"off_boost", "8":"schedule_boost", "9":"manual_boost"}.items():
            with self.subTest(code=code):
                result = await self.read(base_frame(mode=code))
                self.assertEqual((result.target, result.mode), (21.5, mode))

    async def test_wrong_device_or_damaged_base_never_populates_settings(self):
        for payload in (base_frame(device="OtherDevice2"), base_frame()[:-1], base_frame(flags="Z!"),
                        {"device_id": "another", "work_mode": "4"}):
            with self.subTest(payload=payload):
                result = await self.read(payload)
                self.assertEqual((result.room, result.target, result.mode, result.heating),
                                 (21.7, None, None, None))

    async def test_unknown_data_never_guesses_a_mode_or_temperature(self):
        for payload in (base_frame(mode="?"), base_frame(manual="FF"), base_frame(manual="0+"),
                        base_frame(flags="09")):
            with self.subTest(payload=payload):
                result = await self.read(payload)
                self.assertIsNone(result.target)
                self.assertEqual(result.room, 21.7)
        result = await self.read(base_frame(mode="?", demand="x"))
        self.assertIsNone(result.mode)
        self.assertIsNone(result.heating)

    async def test_unrelated_status_uses_only_selected_device_list_fields(self):
        result = await self.read("##05?")
        self.assertEqual((result.room, result.target, result.mode, result.heating, result.settings_source),
                         (21.7, 23.5, "manual", True, "device_list"))
        result = await self.read("##05?", {**ROW, "work_mode": "0", "autoTemp": None, "th_work": None})
        self.assertIsNone(result.target)
        self.assertIsNone(result.heating)
        result = await self.read("##05?", {**ROW, "disOnOff": "09"})
        self.assertIsNone(result.target)

    async def test_partial_status_outage_keeps_the_fresh_list(self):
        result = await self.read(CloudTransportError("secure_connection_failed"))
        self.assertEqual((result.room, result.target), (21.7, 23.5))
        with self.assertRaises(CloudAuthError):
            await self.read(CloudAuthError("authentication_rejected"))

    async def test_offline_device_has_no_settings_and_no_status_request(self):
        result = await self.read(None, {**ROW, "online": False})
        self.assertEqual((result.online, result.room, result.target, result.mode), (False, None, None, None))
        self.assertEqual(self.client._post.await_count, 1)

    def test_existing_confirmed_celsius_survives_unrelated_display_bits(self):
        legacy = hashlib.sha256(b"a1").hexdigest()
        for signature in (legacy, type22_display_signature(ROW)):
            self.assertEqual(decode_list_room({**ROW, "disOnOff": "40"}, "22", signature).room, 21.7)
            for changes in ({"disOnOff": "48"}, {"disOnOff": "other"}, {"temp_unit": "F"}):
                with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                    decode_list_room({**ROW, **changes}, "22", signature)
        with self.assertRaises(ProtocolError):
            decode_list_room(ROW, "22", hashlib.sha256(b"09").hexdigest())
