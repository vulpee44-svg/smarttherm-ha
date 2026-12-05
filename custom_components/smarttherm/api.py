"""Experimental cloud adapter: HTTPS only, reads only, no raw response logging."""
import asyncio
import json
import secrets
from dataclasses import dataclass, field
import aiohttp
from .const import API_ORIGIN
from .model import (
    LIST_READING_FIELDS, TYPE22_SETTINGS_FIELDS, ProtocolError, decode_list_room, decode_state,
    with_type22_settings,
)
from .protocol import list_format, type22_status_fields, type22_status_reply_id

class CloudError(Exception):
    pass
class CloudAuthError(CloudError):
    pass
class CloudTransportError(CloudError):
    pass

@dataclass(frozen=True)
class Account:
    user_id: str = field(repr=False)
    token: str = field(repr=False)

@dataclass(frozen=True)
class Device:
    device_id: str = field(repr=False)
    name: str = field(repr=False)
    fields: dict = field(default_factory=dict, repr=False, compare=False)
    format_summary: str = field(default="", repr=False, compare=False)

# Restrict every request to these three endpoints. No write APIs exist in this version.
READ_ENDPOINTS = frozenset({"login", "getDeviceListNew", "getDeviceStatus"})
PAGE_SIZE = 12
MAX_DEVICE_PAGES = 128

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
                try:
                    return json.loads(text)
                except (ValueError, RecursionError):
                    if endpoint == "getDeviceStatus":
                        # Only the shape is used for an unknown status response.
                        return text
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
        """Enumerate the online device filter used by the app without returning a partial list."""
        devices = []
        seen = set()
        for page in range(1, MAX_DEVICE_PAGES + 1):
            result = await self._post("getDeviceListNew", {
                **self._auth(account), "pageNum": str(page), "pageSize": str(PAGE_SIZE),
                "online": "1", "device_type": "01,02,04,05,06,07,22,08,25,39",
            })
            items = result.get("devices") if isinstance(result, dict) else None
            if not isinstance(items, list) or len(items) > PAGE_SIZE:
                raise ProtocolError("unsupported_device_list")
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
                fields = {key: item[key] for key in LIST_READING_FIELDS if key in item}
                if type(item.get("device_type")) in (str, int) and str(item["device_type"]) == "22":
                    fields.update({key: item[key] for key in TYPE22_SETTINGS_FIELDS if key in item})
                label = name if isinstance(name, str) and name.strip() else "SmartTherm"
                devices.append(Device(did, label, fields, list_format(item)))
            if len(items) < PAGE_SIZE:
                return devices
        raise ProtocolError("device_list_limit")

    async def device(self, account, device_id):
        for item in await self.devices(account):
            if item.device_id == device_id:
                return item
        raise ProtocolError("missing_from_online_list")

    async def status_payload(self, account, device_id, *, message_id=None):
        data = {**self._auth(account), "device_id": device_id}
        if message_id is not None:
            data["messageId"] = message_id
        return await self._post("getDeviceStatus", data)

    async def check_status_replies(self, account, device_id, display_signature):
        """Check two tagged status reads on demand. Only aggregate counts leave the client."""
        device = await self.device(account, device_id)
        room = decode_list_room(device.fields, "22", display_signature)
        if not room.online:
            raise ProtocolError("missing_from_online_list")

        # The type 22 app uses this four-digit hexadecimal range for request IDs.
        requests = secrets.SystemRandom().sample(range(4100, 32767), 2)
        replies = []
        matches = 0
        transport_errors = 0
        for number in requests:
            reference = format(number, "04x")
            try:
                payload = await self.status_payload(account, device_id, message_id=reference)
                reply = type22_status_reply_id(payload, device_id, room)
            except CloudTransportError:
                transport_errors += 1
                continue
            except ProtocolError:
                continue
            if reply is not None:
                replies.append(reply)
                matches += int(reply == reference)
        return {
            "requests_sent": len(requests),
            "valid_status_replies": len(replies),
            "matching_request_ids": matches,
            "repeated_reply_id": replies[0] == replies[1] if len(replies) == 2 else None,
            "transport_errors": transport_errors,
        }

    async def state(self, account, device_id):
        return decode_state(await self.status_payload(account, device_id), device_id)

    async def list_room(self, account, device_id, expected_type, display_signature=None):
        device = await self.device(account, device_id)
        return decode_list_room(device.fields, expected_type, display_signature)

    async def type22_state(self, account, device_id, display_signature):
        """Read room and settings for one identified online thermostat, using only HTTPS reads."""
        device = await self.device(account, device_id)
        room = decode_list_room(device.fields, "22", display_signature)
        if not room.online:
            return room
        try:
            payload = await self.status_payload(account, device_id)
        except CloudTransportError:
            payload = None
        except ProtocolError:
            return room
        # A conflicting identity must never be treated as this thermostat's status.
        if isinstance(payload, dict) and "device_id" in payload and payload["device_id"] != device_id:
            return room
        try:
            fields = type22_status_fields(payload, device_id)
        except ProtocolError:
            return room
        if fields is not None:
            return with_type22_settings(room, fields, "device_status")
        # Some responses are opaque. The app also receives these explicit model
        # fields in the fresh, identity-checked device list.
        return with_type22_settings(room, device.fields, "device_list")
