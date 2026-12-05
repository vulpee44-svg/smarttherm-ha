"""Experimental cloud adapter: HTTPS only, reads only, no raw response logging."""
import asyncio
import json
from dataclasses import dataclass, field
import aiohttp
from .const import API_ORIGIN
from .model import ProtocolError, decode_state
from .protocol import inspect_frame

class CloudError(Exception):
    pass
class CloudAuthError(CloudError):
    pass
class CloudTransportError(CloudError):
    pass

@dataclass(frozen=True)
class Account:
    user_id: str
    token: str = field(repr=False)

@dataclass(frozen=True)
class Device:
    device_id: str
    name: str

# Restrict every request to these three endpoints. No write APIs exist in this version.
READ_ENDPOINTS = frozenset({"login", "getDeviceListNew", "getDeviceStatus"})

class CloudClient:
    def __init__(self, session):
        self._session = session

    async def _post(self, endpoint, data):
        if endpoint not in READ_ENDPOINTS:
            raise CloudError("endpoint_not_allowed")
        try:
            async with self._session.post(
                API_ORIGIN + "/ocstat/" + endpoint, data=data,
                ssl=True, allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as response:
                if response.status in (401, 403):
                    raise CloudAuthError("authentication_rejected")
                if response.status != 200:
                    raise CloudTransportError("unexpected_http_status")
                payload = bytearray()
                async for chunk in response.content.iter_chunked(16384):
                    payload.extend(chunk)
                    if len(payload) > 1024 * 1024:
                        raise ProtocolError("oversized_response")
                try:
                    text = payload.decode("utf-8").strip()
                except UnicodeError:
                    raise ProtocolError("unsupported_response") from None
                if text.startswith("##"):
                    inspect_frame(text)
                    raise ProtocolError("raw_frame_requires_validation")
                try:
                    return json.loads(text)
                except ValueError:
                    raise ProtocolError("unsupported_response") from None
        except (aiohttp.ClientError, asyncio.TimeoutError):
            # Never include raw exceptions/URLs/response bodies in logs or UI.
            raise CloudTransportError("secure_connection_failed") from None

    async def login(self, email, password):
        result = await self._post("login", {"email": email, "password": password})
        user = result.get("user") if isinstance(result, dict) else None
        if not isinstance(user, dict):
            raise ProtocolError("unsupported_login_response")
        uid, token = user.get("id"), user.get("token")
        if isinstance(uid, bool) or not isinstance(uid, (str, int)) or not str(uid).strip() or not isinstance(token, str) or not token.strip():
            raise ProtocolError("unsupported_login_response")
        return Account(str(uid), token)

    @staticmethod
    def _auth(account):
        return {"user_id": account.user_id, "token": account.token}

    async def devices(self, account):
        # Request fields/defaults independently checked in the APK bytecode.
        # First page only; the app's initial filter is deliberately preserved.
        result = await self._post("getDeviceListNew", {
            **self._auth(account), "pageNum": "1", "pageSize": "12", "online": "1",
            "device_type": "01,02,04,05,06,07,22,08,25,39",
        })
        items = result.get("devices") if isinstance(result, dict) else None
        if not isinstance(items, list):
            raise ProtocolError("unsupported_device_list")
        devices = []
        seen = set()
        for item in items:
            if not isinstance(item, dict):
                raise ProtocolError("unsupported_device_list")
            did = item.get("device_id")
            if not isinstance(did, str) or not did.strip():
                raise ProtocolError("unsupported_device_list")
            if did in seen:
                raise ProtocolError("duplicate_device_id")
            seen.add(did)
            name = item.get("device_name")
            devices.append(Device(did, name if isinstance(name, str) and name.strip() else "SmartTherm"))
        return devices

    async def state(self, account, device_id):
        result = await self._post("getDeviceStatus", {**self._auth(account), "device_id": device_id})
        return decode_state(result, device_id)
