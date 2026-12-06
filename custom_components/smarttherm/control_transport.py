"""Authenticated HTTPS transport for an enrolled type 22 thermostat."""
import asyncio
from collections import deque
from dataclasses import dataclass
import json
import re
import secrets

import aiohttp

from custom_components.smarttherm.api import CloudError
from custom_components.smarttherm.const import API_ORIGIN
from custom_components.smarttherm.model import ProtocolError, State, decode_list_room, temperature_dc, with_type22_settings
from custom_components.smarttherm.protocol import type22_status_fields, type22_status_reply_id


_REPLY_LIMIT = 16384
_MESSAGE_CLASSES = {
    "success": "success", "ok": "success", "成功": "success", "操作成功": "success",
    "failed": "failed", "fail": "failed", "失败": "failed", "操作失败": "failed",
    "device offline": "device_offline", "设备不在线": "device_offline", "设备离线": "device_offline",
    "invalid token": "invalid_token", "token expired": "expired_token",
    "invalid parameter": "invalid_parameter", "parameter error": "invalid_parameter",
    "参数错误": "invalid_parameter", "参数不正确": "invalid_parameter",
    "设备未连接": "device_offline", "设备不在线！": "device_offline",
    "无权限": "permission_denied", "没有权限": "permission_denied", "无权操作": "permission_denied",
    "请求超时": "timeout", "操作超时": "timeout", "timeout": "timeout",
}


def describe_response(status, body, device_id, reference=None):
    """Expose selected typed fields. Free text and identifiers never leave this function."""
    result = {"http": status}
    if not body:
        return {**result, "body": "empty"}
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError, RecursionError):
        kind = "frame" if body.startswith(b"##") else "other"
        if body.lower().startswith((b"<!doctype html", b"<html")):
            kind = "html"
        return {**result, "body": kind}
    if not isinstance(payload, dict):
        return {**result, "body": "other_json"}
    result["body"] = "object"
    flag = payload.get("statu")
    if type(flag) is bool:
        result["statu"] = flag
    elif isinstance(flag, str) and flag.lower() in ("true", "false"):
        result["statu"] = flag.lower() == "true"
    for key in ("error_code", "tcpCode"):
        value = payload.get(key)
        if type(value) is int or (isinstance(value, str) and re.fullmatch(r"-?\d{1,6}", value)):
            if -999999 <= int(value) <= 999999:
                result[key] = int(value)
    if payload.get("device_id") not in (None, ""):
        result["device_matches"] = payload["device_id"] == device_id
    if reference and payload.get("messageId") not in (None, ""):
        result["reference_matches"] = str(payload["messageId"]).lower() == reference
    msg = payload.get("message")
    if isinstance(msg, str) and msg.strip():
        result["message_class"] = _MESSAGE_CLASSES.get(msg.strip().casefold(), "unrecognized")
    return result


@dataclass(frozen=True)
class Snapshot:
    state: State
    reference: str
    current: float | None
    scheduled: float | None


class Device:
    def __init__(self, coordinator, session, installation_suffix, is_bound=None):
        uid = coordinator.account.user_id
        if not re.fullmatch(r"[0-9]{1,7}", uid) or not re.fullmatch(r"-[0-9a-f]{12}", installation_suffix):
            raise ValueError("unsupported_installation_identity")
        self.coordinator = coordinator
        self.session = session
        self.is_bound = is_bound
        self.client_id = uid.zfill(7) + installation_suffix
        self._recent = deque(maxlen=32)

    def reference(self):
        while True:
            ref = format(4100 + secrets.randbelow(28667), "04x")
            if ref not in self._recent:
                self._recent.append(ref)
                return ref

    async def _request(self, endpoint, data):
        account = self.coordinator.account
        form = {"user_id": account.user_id, "token": account.token, "userid_phoneid": self.client_id, **data}
        try:
            async with self.session.post(
                API_ORIGIN + "/ocstat/" + endpoint, data=form, ssl=True, allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=12),
            ) as response:
                body = bytearray()
                async for chunk in response.content.iter_chunked(4096):
                    body.extend(chunk)
                    if len(body) > _REPLY_LIMIT:
                        return response.status, None
                return response.status, bytes(body).strip()
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return None, None

    async def read(self, reference=None):
        """A missing reference deliberately requests the app's post-write status."""
        c = self.coordinator
        try:
            device = await c.client.device(c.account, c.device_id)
            room = decode_list_room(device.fields, "22", c.list_display_signature)
            if not room.online:
                return None
            data = {"device_id": c.device_id}
            if reference is not None:
                data["messageId"] = reference
            status, body = await self._request("getDeviceStatus", data)
            if status != 200 or not body:
                return None
            frame = body.decode("ascii")
            if frame.startswith('"'):
                frame = json.loads(frame)
            if not isinstance(frame, str):
                return None
            reply = type22_status_reply_id(frame, c.device_id, room)
            if reply is None or (reference is not None and reply != reference) or frame[54] != "0":
                return None
            fields = type22_status_fields(frame, c.device_id)
            return Snapshot(with_type22_settings(room, fields, "device_status"), reply,
                            temperature_dc(fields["current_temprature"], 5, 35),
                            temperature_dc(fields["autoTemp"], 5, 35))
        except (CloudError, ProtocolError, UnicodeError, ValueError):
            return None

    async def send(self, mode, target, reference):
        if self.is_bound is not None and not self.is_bound():
            return {"http": None, "body": "unavailable"}
        codes = {"schedule": "0", "temporary_manual": "1", "off": "4", "manual": "5"}
        if mode not in codes or type(target) not in (int, float) or not 5 <= target <= 35 or target * 2 % 1:
            raise ValueError("unsupported_control")
        status, body = await self._request("setThermostatWorkModeNew", {
            "device_id": self.coordinator.device_id, "messageId": reference, "work_mode": codes[mode],
            "current_temprature": str(int(target * 10)),
        })
        if body is None:
            return {"http": status, "body": "unavailable"}
        return describe_response(status, body, self.coordinator.device_id, reference)
