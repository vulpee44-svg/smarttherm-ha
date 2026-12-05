import asyncio
import json
import unittest
from custom_components.smarttherm.model import DemoDevice, decode_state, validate_target, ProtocolError
from custom_components.smarttherm.api import CloudClient, CloudError, CloudTransportError, CloudAuthError, Account
from custom_components.smarttherm.protocol import inspect_frame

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

if __name__ == '__main__': unittest.main()
