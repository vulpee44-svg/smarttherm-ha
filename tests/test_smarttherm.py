import asyncio
import json
import unittest
from custom_components.smarttherm.model import (
    DemoDevice, decode_list_room, decode_state, list_device_type, type22_display_signature,
    validate_target, ProtocolError,
)
from custom_components.smarttherm.api import CloudClient, CloudError, CloudTransportError, CloudAuthError, Account
from custom_components.smarttherm.protocol import inspect_frame, list_format, response_format

BEAN = dict(device_id="fixture-1", device_type="02", disOnOff="01", online=True,
            inside_temparature=61, current_temprature=60, autoTemp=200, th_work="0", work_mode="5")

class FakeContent:
    def __init__(self, body): self.body = body
    async def iter_chunked(self, size):
        for p in range(0, len(self.body), size): yield self.body[p:p+size]
class FakeResponse:
    def __init__(self, body, status): self.status=status; self.content=FakeContent(body)
    async def __aenter__(self): return self
    async def __aexit__(self, *exc): return False
class FakeSession:
    def __init__(self, responses): self.responses=list(responses); self.calls=[]
    def post(self, url, **kwargs):
        self.calls.append((url, kwargs)); body,status=self.responses.pop(0)
        return FakeResponse(body,status)

def fixture(value, status=200): return (json.dumps(value).encode(), status)

class ModelTests(unittest.TestCase):
    def test_demo_target(self):
        d=DemoDevice(); self.assertFalse(d.set_target(17).heating); self.assertTrue(d.set_target(21).heating)
    def test_demo_off(self):
        d=DemoDevice(); self.assertFalse(d.set_mode("off").heating); self.assertTrue(d.set_mode("manual").heating)
    def test_demo_auto(self): self.assertEqual(DemoDevice().set_mode("schedule").mode,"schedule")
    def test_target_rejects(self):
        for v in [True, 4.5, 35.5, 20.2, "nan", "inf", None, "abc"]:
            with self.subTest(v=v), self.assertRaises(ValueError): validate_target(v)
    def test_target_valid(self): self.assertEqual(validate_target(20.5), 20.5)
    def test_manual(self):
        s=decode_state(BEAN,"fixture-1"); self.assertEqual((s.room,s.target,s.mode,s.heating),(6.1,6.0,"manual",False))
    def test_schedule(self): self.assertEqual(decode_state({**BEAN,"work_mode":"0"},"fixture-1").target,20)
    def test_off(self): self.assertIsNone(decode_state({**BEAN,"work_mode":"4"},"fixture-1").target)
    def test_unknown_heating(self):
        for x in [None,"2","unknown"]: self.assertIsNone(decode_state({**BEAN,"th_work":x},"fixture-1").heating)
    def test_offline(self):
        s=decode_state({**BEAN,"online":False},"fixture-1"); self.assertFalse(s.online); self.assertIsNone(s.heating); self.assertIsNone(s.room)
    def test_reject_ambiguous(self):
        for changes in [{"device_type":"03"},{"disOnOff":"09"},{"work_mode":"2"},{"device_id":"other"},{"online":None},{"inside_temparature":None}]:
            with self.subTest(changes=changes), self.assertRaises(ProtocolError): decode_state({**BEAN,**changes},"fixture-1")
    def test_frame(self): self.assertEqual(inspect_frame("##061x"),{"length":6,"message_type":"1"})
    def test_frame_invalid(self):
        for x in ["##081x","##zz1x","##04","hello", "##061é"]:
            with self.subTest(x=x), self.assertRaises(ProtocolError): inspect_frame(x)

class CloudTests(unittest.IsolatedAsyncioTestCase):
    async def test_login_devices_state(self):
        s=FakeSession([fixture({"user":{"id":"42","token":"fixture-token"}}),fixture({"devices":[{"device_id":"fixture-1","device_name":"Test"}]}),fixture(BEAN)])
        c=CloudClient(s); a=await c.login("fixture@example.invalid","fake-password"); devices=await c.devices(a); state=await c.state(a,devices[0].device_id)
        self.assertEqual(state.room,6.1)
        self.assertEqual([x[0].rsplit('/',1)[1] for x in s.calls],["login","getDeviceListNew","getDeviceStatus"])
        for url, kw in s.calls:
            self.assertTrue(url.startswith("https://www.ocstat-thermostat.com/")); self.assertIs(kw["ssl"],True); self.assertIs(kw["allow_redirects"],False)
        self.assertNotIn("password",s.calls[1][1]["data"]); self.assertNotIn("fixture-token",repr(a))
    async def test_no_write_endpoint(self):
        s=FakeSession([])
        with self.assertRaises(CloudError): await CloudClient(s)._post("setThermostatWorkModeNew",{})
        self.assertEqual(s.calls,[])
    async def test_redirect_rejected(self):
        s=FakeSession([(b"",302)])
        with self.assertRaises(CloudTransportError): await CloudClient(s).login("test","test")
        self.assertEqual(len(s.calls),1)
    async def test_raw_frame_fails_closed(self):
        s=FakeSession([(b"##061x",200)])
        with self.assertRaises(ProtocolError): await CloudClient(s).state(Account("42","fixture"),"fixture-1")
    async def test_invalid_auth(self):
        with self.assertRaises(CloudAuthError): await CloudClient(FakeSession([(b"",401)])).login("test","test")
    async def test_unknown_login(self):
        with self.assertRaises(ProtocolError): await CloudClient(FakeSession([fixture({"status":"unknown"})])).login("test","test")
    async def test_duplicate_device(self):
        with self.assertRaises(ProtocolError): await CloudClient(FakeSession([fixture({"devices":[{"device_id":"1"},{"device_id":"1"}]})])).devices(Account("42","fixture"))

class ListRoomTests(unittest.TestCase):
    def setUp(self):
        self.row = {"device_type": "02", "inside_temparature": "214",
                    "current_temprature": "250", "online": "1"}

    def test_only_measured_room_is_returned(self):
        for code in ("02", "2", 2):
            with self.subTest(code=code):
                state = decode_list_room({**self.row, "device_type": code}, "02")
                self.assertEqual(state.room, 21.4)
                self.assertTrue(state.online)
                self.assertIsNone(state.target)
                self.assertIsNone(state.heating)
                self.assertIsNone(state.mode)

    def test_offline_and_unknown_availability(self):
        for offline in (False, 0, "0"):
            state = decode_list_room({**self.row, "online": offline}, "02")
            self.assertFalse(state.online)
            self.assertIsNone(state.room)
        for value in (None, "maybe", 1.0, 7):
            with self.subTest(value=value), self.assertRaises(ProtocolError):
                decode_list_room({**self.row, "online": value}, "02")
        filtered = {k: v for k, v in self.row.items() if k != "online"}
        self.assertEqual(decode_list_room(filtered, "02").room, 21.4)

    def test_device_type_is_bound(self):
        for value in ("81", True, None, "01"):
            with self.subTest(value=value), self.assertRaises(ProtocolError):
                decode_list_room({**self.row, "device_type": value}, "02")
        self.assertEqual(list_device_type(1), "01")

    def test_reference_must_equal_the_online_room_reading(self):
        reading = decode_list_room(self.row, "02")
        self.assertTrue(reading.matches_room_celsius(21.4))
        for value in (25, 21.3, "21.4", True, None, float("nan")):
            with self.subTest(reference=value):
                self.assertFalse(reading.matches_room_celsius(value))
        offline = decode_list_room({**self.row, "online": False}, "02")
        self.assertFalse(offline.matches_room_celsius(21.4))

    def test_type22_requires_the_verified_display_configuration(self):
        row = {**self.row, "device_type": "22", "online": True, "disOnOff": "test-mode"}
        signature = type22_display_signature(row)
        self.assertNotEqual(signature, row["disOnOff"])
        self.assertEqual(list_device_type(22), "22")
        for marker in (None, type22_display_signature({**row, "disOnOff": "other-mode"})):
            with self.subTest(marker=marker), self.assertRaises(ProtocolError):
                decode_list_room(row, "22", marker)
        result = decode_list_room(row, "22", signature)
        self.assertTrue(result.matches_room_celsius(21.4))
        self.assertFalse(result.matches_room_celsius(25.0))
        self.assertIsNone(result.target)
        self.assertIsNone(result.heating)

    def test_type22_stops_on_unit_conflicts_and_missing_evidence(self):
        row = {**self.row, "device_type": "22", "online": True, "disOnOff": "test-mode"}
        signature = type22_display_signature(row)
        for key in ("online", "disOnOff", "inside_temparature"):
            with self.subTest(missing=key), self.assertRaises(ProtocolError):
                decode_list_room({k: v for k, v in row.items() if k != key}, "22", signature)
        with self.assertRaises(ProtocolError):
            decode_list_room({**row, "temp_unit": "°F"}, "22", signature)
        offline = decode_list_room({**row, "online": False}, "22", signature)
        self.assertFalse(offline.online)
        self.assertIsNone(offline.room)
        with self.assertRaises(ProtocolError):
            decode_state({**BEAN, "device_type": "22"}, "fixture-1")

    def test_missing_and_unscaled_measurements_never_use_target(self):
        for value in (None, "", True, "21.4", 21.4, "9999", "-9999"):
            with self.subTest(value=value), self.assertRaises(ProtocolError):
                decode_list_room({**self.row, "inside_temparature": value}, "02")

    def test_unit_conflicts_stop_the_read(self):
        for fields in ({"disOnOff": "09"}, {"disOnOff": "?"}, {"temp_unit": "°F"},
                       {"temperature_unit": "unknown"}, {"temperature_unit": 0}):
            with self.subTest(fields=fields), self.assertRaises(ProtocolError):
                decode_list_room({**self.row, **fields}, "02")
        for fields in ({"disOnOff": "01"}, {"temperature_unit": "°C"}, {"temp_unit": "Celsius"}):
            self.assertEqual(decode_list_room({**self.row, **fields}, "02").room, 21.4)

    def test_format_output_keeps_only_known_structure(self):
        private = "private-fixture-value"
        doc = {"message": json.dumps({"device_id": private, "token": private}),
               private: private, "data": {"device_name": private}, "status": True}
        summary = response_format(doc)
        self.assertIn("JSON text", summary)
        self.assertIn("device_id=text", summary)
        self.assertNotIn(private, summary)
        self.assertNotIn("token", summary)
        self.assertNotIn("061x", response_format("##061x"))
        self.assertIn("6 chars", response_format("##061x"))
        self.assertEqual(response_format("<html>private-fixture-value</html>"), "HTML")
        self.assertNotIn(private, list_format({**self.row, "device_name": private}))
        self.assertNotIn(private, list_format({**self.row, "inside_temparature": private}))


class CloudListTests(unittest.IsolatedAsyncioTestCase):
    async def test_type22_frame_and_independent_list_measurement(self):
        row = {"device_id": "selected-fixture", "device_type": "22", "online": True,
               "disOnOff": "test-mode", "inside_temparature": "218", "current_temprature": "245"}
        raw_status = b"##3C7" + b"0" * 55
        session = FakeSession([fixture({"devices": [row]}), (raw_status, 200),
                               fixture({"devices": [row]}),
                               fixture({"devices": [{**row, "inside_temparature": "219"}]})])
        client = CloudClient(session)
        account = Account("test", "fixture")
        device, = await client.devices(account)
        status = await client.status_payload(account, device.device_id)
        self.assertEqual(response_format(status), "## frame (60 chars)")
        signature = type22_display_signature(device.fields)
        first = await client.list_room(account, device.device_id, "22", signature)
        self.assertTrue(first.matches_room_celsius(21.8))
        self.assertEqual((await client.list_room(account, device.device_id, "22", signature)).room, 21.9)
        self.assertEqual([url.rsplit("/", 1)[1] for url, _ in session.calls],
                         ["getDeviceListNew", "getDeviceStatus", "getDeviceListNew", "getDeviceListNew"])

    async def test_polls_fresh_selected_id_only(self):
        first = {"device_id": "first-fixture", "device_type": "02", "inside_temparature": "290"}
        chosen = {"device_id": "chosen-fixture", "device_type": "02", "inside_temparature": "214"}
        session = FakeSession([fixture({"devices": [first, chosen]}),
                               fixture({"devices": [{**chosen, "inside_temparature": "215"}, first]})])
        client = CloudClient(session)
        account = Account("test", "fixture")
        self.assertEqual((await client.list_room(account, "chosen-fixture", "02")).room, 21.4)
        self.assertEqual((await client.list_room(account, "chosen-fixture", "02")).room, 21.5)
        for url, options in session.calls:
            self.assertTrue(url.endswith("/getDeviceListNew"))
            self.assertEqual(options["data"]["online"], "1")
            self.assertTrue(options["ssl"])
            self.assertFalse(options["allow_redirects"])

    async def test_missing_and_duplicate_selected_id_fail(self):
        row = {"device_id": "selected", "device_type": "02", "inside_temparature": "214"}
        for devices in ([], [{**row, "device_id": "other"}], [row, row]):
            with self.subTest(devices=devices), self.assertRaises(ProtocolError):
                await CloudClient(FakeSession([fixture({"devices": devices})])).list_room(
                    Account("test", "fixture"), "selected", "02")

    async def test_list_does_not_retain_personal_fields_or_raw_messages(self):
        row = {"device_id": "selected", "device_type": "02", "inside_temparature": "214",
               "token": "private-fixture", "message": "private-fixture"}
        client = CloudClient(FakeSession([fixture({"devices": [row]})]))
        device, = await client.devices(Account("test", "fixture"))
        self.assertEqual(set(device.fields), {"device_type", "inside_temparature"})
        self.assertNotIn("private-fixture", device.format_summary)

    async def test_opaque_status_is_classified_without_decoding_a_temperature(self):
        client = CloudClient(FakeSession([fixture({"message": "##061x"})]))
        payload = await client.status_payload(Account("test", "fixture"), "selected")
        self.assertIn("## frame", response_format(payload))
        with self.assertRaises(ProtocolError):
            decode_state(payload, "selected")


if __name__ == '__main__': unittest.main()
