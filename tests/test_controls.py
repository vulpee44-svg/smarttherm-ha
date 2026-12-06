import asyncio
import copy
import ssl
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
import trustme

from custom_components.smarttherm.control import ControlError, Controller, plan
from custom_components.smarttherm.control_transport import Device, Snapshot
from custom_components.smarttherm.api import Account, CloudClient
from custom_components.smarttherm.model import State, type22_display_signature


def observation(mode="manual", current=12, schedule=18):
    target = None if mode == "off" else (schedule if mode == "schedule" else current)
    return Snapshot(State(17.2, target, mode, False, True, "device_status"), "1234", current, schedule)


class PlanTests(unittest.TestCase):
    def test_schedule_uses_active_device_program_and_does_not_change_table(self):
        self.assertEqual(plan(observation(), "mode", "schedule", {}), ("schedule", 18))
        self.assertEqual(plan(observation("schedule"), "temperature", 17.5, {}), ("temporary_manual", 17.5))
        self.assertEqual(plan(observation("temporary_manual"), "mode", "schedule", {}), ("schedule", 18))

    def test_manual_remembers_its_own_temperature_and_off_carries_known_field(self):
        self.assertEqual(plan(observation("off", 20), "mode", "manual", {"manual": 12}), ("manual", 12))
        self.assertEqual(plan(observation(), "mode", "off", {}), ("off", 12))
        with self.assertRaises(ControlError):
            plan(observation("schedule"), "mode", "manual", {})
        with self.assertRaises(ControlError):
            plan(observation(schedule=None), "mode", "schedule", {})

    def test_off_specials_and_invalid_temperatures(self):
        for value in (None, float("nan"), 4.5, 35.5, 12.3, True):
            with self.subTest(value=value), self.assertRaises(ControlError):
                plan(observation(), "temperature", value, {})
        for mode in ("off", "holiday", "manual_boost"):
            with self.subTest(mode=mode), self.assertRaises(ControlError):
                plan(observation(mode), "temperature", 15, {})
        self.assertIsNone(plan(observation(), "mode", "manual", {}))
        self.assertIsNone(plan(observation(), "temperature", 12, {}))


class ControlsTlsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.did = "TestDevice22"
        self.mode, self.current, self.scheduled = "5", 120, 180
        self.ref = "0000"
        self.lock = "0"
        self.script = ""
        self.sent, self.saved = [], []
        self.row = {"device_type": "22", "device_id": self.did, "online": True,
                    "disOnOff": "00", "inside_temparature": "173"}
        ca = trustme.CA()
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ca.issue_cert("localhost").configure_cert(ctx)
        trust = ssl.create_default_context()
        ca.configure_trust(trust)
        app = web.Application()
        app.router.add_post("/ocstat/{name}", self.respond)
        server = TestServer(app)
        await server.start_server(ssl=ctx)
        self.addAsyncCleanup(server.close)
        origin = str(server.make_url("/").with_host("localhost")).rstrip("/")
        self.enterContext(patch("custom_components.smarttherm.control_transport.API_ORIGIN", origin))
        self.enterContext(patch("custom_components.smarttherm.api.API_ORIGIN", origin))
        session = aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=trust))
        self.addAsyncCleanup(session.close)
        coordinator = SimpleNamespace(client=CloudClient(session), account=Account("42", "fixture-token"),
                                      device_id=self.did, list_display_signature=type22_display_signature(self.row))
        device = Device(coordinator, session, "-abcdef123456")
        async def save(data):
            self.saved.append(copy.deepcopy(data))
        self.published = Mock()
        self.ctrl = Controller(device, {}, save, self.published, AsyncMock())

    async def respond(self, request):
        name = request.match_info["name"]
        form = await request.post()
        self.assertEqual((form["user_id"], form["token"]), ("42", "fixture-token"))
        if name == "getDeviceListNew":
            return web.json_response({"devices": [self.row]})
        self.assertEqual((form["userid_phoneid"], form["device_id"]), ("0000042-abcdef123456", self.did))
        if name == "getDeviceStatus":
            ref = form.get("messageId", self.ref)
            if self.script == "no-ack" and "messageId" not in form:
                ref = "0000"
            frame = ("##3CL" + self.did + self.mode + "0" + format(self.current // 5, "02x")
                     + "0" * 15 + format(self.scheduled // 5, "02x") + "00" + "0" * 14 + self.lock + "0" + ref)
            return web.Response(text=frame)
        self.assertEqual(name, "setThermostatWorkModeNew")
        self.assertIn("pending", self.saved[-1])
        self.sent.append((form["work_mode"], int(form["current_temprature"])))
        self.ref = form["messageId"]
        if self.script == "redirect":
            return web.Response(status=307, headers={"Location":"/should-not-follow"})
        if self.script != "no-change":
            self.mode, self.current = self.sent[-1]
        if self.script == "recompute-schedule" and self.mode == "0":
            self.scheduled = 200
        return web.json_response({"statu": True, "error_code": 0, "messageId": self.ref})

    async def test_complete_mode_sequence_and_temporary_setpoint(self):
        await self.ctrl.apply("mode", "schedule", "manual", 12)
        await self.ctrl.apply("temperature", 17.5, "schedule", 18)
        await self.ctrl.apply("mode", "schedule", "temporary_manual", 17.5)
        await self.ctrl.apply("mode", "off", "schedule", 18)
        await self.ctrl.apply("mode", "manual", "off", None)
        self.assertEqual(self.sent, [("0",180),("1",175),("0",180),("4",180),("5",120)])
        self.assertEqual((self.mode,self.current,self.scheduled), ("5",120,180))
        self.assertNotIn("pending", self.ctrl.memory)

    async def test_plus_minus_use_device_receipt_and_fresh_reads(self):
        await self.ctrl.apply("temperature", 12.5, "manual", 12)
        await self.ctrl.apply("temperature", 12.0, "manual", 12.5)
        self.assertEqual(self.sent, [("5",125),("5",120)])
        self.assertTrue(self.ctrl.memory["last"]["confirmed"])

    async def test_new_active_period_can_replace_auxiliary_value_before_ack(self):
        self.script = "recompute-schedule"
        self.assertEqual(await self.ctrl.apply("mode", "schedule", "manual", 12), "schedule")
        self.assertEqual(self.published.call_args.args[0].target, 20)
        self.assertEqual(self.sent, [("0",180)])

    async def test_delayed_active_period_is_read_back_without_additional_writes(self):
        await self.ctrl.apply("mode", "schedule", "manual", 12)
        self.scheduled = 200
        await self.ctrl.follow_schedule(lambda: True)
        self.assertEqual(self.published.call_args.args[0].target, 20)
        self.assertEqual(self.sent, [("0",180)])

    async def test_schedule_followups_stop_on_manual_or_concurrent_action(self):
        self.published.reset_mock()
        await self.ctrl.follow_schedule(lambda: False)
        self.published.assert_not_called()
        async with self.ctrl.lock:
            await self.ctrl.follow_schedule(lambda: True)
        self.published.assert_not_called()
        await self.ctrl.follow_schedule(lambda: True)
        self.published.assert_called_once()
        self.assertFalse(self.sent)

    async def test_stale_card_after_phone_change_sends_nothing(self):
        self.current = 110
        with self.assertRaisesRegex(ControlError, "între timp"):
            await self.ctrl.apply("temperature", 12.5, "manual", 12)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.published.call_args.args[0].target, 11)

    async def test_locked_device_cannot_receive_any_command(self):
        self.lock = "1"
        with self.assertRaises(ControlError):
            await self.ctrl.apply("mode", "off", "manual", 12)
        self.assertFalse(self.sent)

    async def test_lost_registry_binding_blocks_write(self):
        self.ctrl.device.is_bound = lambda: False
        receipt = await self.ctrl.device.send("manual", 19, self.ctrl.device.reference())
        self.assertIsNone(receipt["http"])
        self.assertFalse(self.sent)

    async def test_conflicting_concurrent_click_is_not_queued(self):
        async with self.ctrl.lock:
            with self.assertRaisesRegex(ControlError, "curs"):
                await self.ctrl.apply("mode", "off", "manual", 12)
        self.assertFalse(self.sent)

    async def test_missing_ack_never_shows_confirmed_but_publishes_actual_state(self):
        self.script = "no-ack"
        with self.assertRaisesRegex(ControlError, "neconfirmată"):
            await self.ctrl.apply("temperature", 12.5, "manual", 12)
        self.assertEqual(self.published.call_args.args[0].target, 12.5)
        self.assertFalse(self.ctrl.memory["last"]["confirmed"])
        self.assertEqual(self.sent, [("5",125)])

    async def test_unchanged_http_200_and_process_restart_never_replay(self):
        self.script = "no-change"
        with self.assertRaises(ControlError):
            await self.ctrl.apply("temperature", 12.5, "manual", 12)
        cold = Controller(self.ctrl.device, self.saved[-1], AsyncMock(), Mock(), AsyncMock())
        with self.assertRaisesRegex(ControlError, "precedentă"):
            await cold.apply("temperature", 12.5, "manual", 12)
        self.assertEqual(self.sent, [("5",125)])
        self.assertEqual(self.published.call_args.args[0].target, 12.0)

    async def test_redirect_is_never_followed(self):
        self.script = "redirect"
        with self.assertRaises(ControlError):
            await self.ctrl.apply("mode", "off", "manual", 12)
        self.assertEqual(self.ctrl.memory["last"]["http"], 307)
        self.assertEqual(len(self.sent), 1)
