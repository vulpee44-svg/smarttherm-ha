"""Exercise the actual HTTP client against an isolated TLS server with fictional data."""
import ssl
import unittest
from unittest.mock import patch

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
import trustme

from custom_components.smarttherm.api import CloudClient, CloudTransportError
from custom_components.smarttherm.model import type22_display_signature


class HttpsIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        ca = trustme.CA()
        server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ca.issue_cert("localhost").configure_cert(server_context)
        trusted = ssl.create_default_context()
        ca.configure_trust(trusted)
        self.calls = []
        self.redirect = False
        app = web.Application()
        app.router.add_post("/ocstat/{endpoint}", self.respond)
        server = TestServer(app)
        await server.start_server(ssl=server_context)
        self.addAsyncCleanup(server.close)
        self.enterContext(patch("custom_components.smarttherm.api.API_ORIGIN",
                                str(server.make_url("/").with_host("localhost")).rstrip("/")))
        session = aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=trusted))
        self.addAsyncCleanup(session.close)
        self.client = CloudClient(session)

    async def respond(self, request):
        endpoint = request.match_info["endpoint"]
        fields = await request.post()
        self.calls.append(endpoint)
        if self.redirect:
            return web.Response(status=307, headers={"Location": "/ocstat/unexpected"})
        if endpoint == "login" and set(fields) == {"email", "password"}:
            return web.json_response({"user": {"id": "test-subject", "token": "test-session"}})
        if fields.get("token") != "test-session" or fields.get("user_id") != "test-subject":
            return web.Response(status=403)
        if endpoint == "getDeviceListNew":
            return web.json_response({"devices": [
                {"device_id": "test-room", "device_type": "22", "online": True,
                 "disOnOff": "synthetic-flags", "inside_temparature": "223"}
            ]})
        if endpoint == "getDeviceStatus":
            return web.Response(text="##05?")
        return web.Response(status=404)

    async def test_login_enumerate_status_and_refresh(self):
        account = await self.client.login("fixture@example.invalid", "synthetic-password")
        device, = await self.client.devices(account)
        self.assertEqual(await self.client.status_payload(account, device.device_id), "##05?")
        reading = await self.client.list_room(account, device.device_id, "22",
                                              type22_display_signature(device.fields))
        self.assertTrue(reading.matches_room_celsius(22.3))
        self.assertEqual(self.calls, ["login", "getDeviceListNew", "getDeviceStatus", "getDeviceListNew"])

    async def test_redirect_is_never_followed(self):
        self.redirect = True
        with self.assertRaises(CloudTransportError):
            await self.client.login("fixture@example.invalid", "synthetic-password")
        self.assertEqual(self.calls, ["login"])

    async def test_untrusted_certificate_blocks_credentials(self):
        async with aiohttp.ClientSession() as session:
            with self.assertRaisesRegex(CloudTransportError, "^secure_connection_failed$"):
                await CloudClient(session).login("fixture@example.invalid", "synthetic-password")
        self.assertEqual(self.calls, [])
