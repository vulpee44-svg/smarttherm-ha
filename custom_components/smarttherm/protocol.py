"""Private setup diagnostics. Only known field names and data types are shown."""
import json
import re

from .model import ProtocolError


_HEX_LENGTH = re.compile(r"[0-9A-Fa-f]{2}")


def _frame_length(header):
    if not _HEX_LENGTH.fullmatch(header):
        raise ProtocolError("invalid_frame_length")
    length = int(header, 16)
    if length < 5:
        raise ProtocolError("invalid_frame_length")
    return length


def inspect_frame(text):
    if not isinstance(text, str) or not text.isascii() or not text.startswith("##") or len(text) < 5:
        raise ProtocolError("unknown_frame")
    length = _frame_length(text[2:4])
    if length != len(text):
        raise ProtocolError("invalid_frame_length")
    if not all(32 <= ord(char) <= 126 for char in text):
        raise ProtocolError("invalid_frame_text")
    return {"length": length, "message_type": text[4]}


class FrameReader:
    """Split the evidenced ASCII envelope. Payloads and unknown message types stay opaque."""

    def __init__(self):
        self._pending = b""

    def feed(self, chunk: bytes) -> list[str]:
        if not isinstance(chunk, bytes) or len(chunk) > 65536:
            self._pending = b""
            raise ProtocolError("invalid_frame_chunk")
        data = self._pending + chunk
        self._pending = b""
        offset = 0
        frames = []
        while offset < len(data):
            remaining = len(data) - offset
            if not data.startswith(b"##"[:min(remaining, 2)], offset):
                raise ProtocolError("unknown_frame")
            if remaining < 4:
                break
            try:
                length = _frame_length(data[offset + 2:offset + 4].decode("ascii"))
                if remaining < length:
                    break
                frame = data[offset:offset + length].decode("ascii")
            except UnicodeDecodeError:
                raise ProtocolError("invalid_frame_text") from None
            inspect_frame(frame)
            frames.append(frame)
            offset += length
        self._pending = data[offset:]
        return frames

    def finish(self):
        """Call on disconnect or at the end of one HTTP body."""
        if self._pending:
            self._pending = b""
            raise ProtocolError("incomplete_frame")


_FORMAT_KEYS = (
    "statu", "status", "state", "error_code", "message", "msg", "data", "result", "device",
    "devices", "tcpCode", "device_id", "device_name", "device_type", "online", "disOnOff",
    "temperature_unit", "temp_unit", "inside_temparature", "current_temprature",
    "inside_temperature", "room_temperature", "device_status", "is_online", "work_mode", "autoTemp", "th_work",
)


def response_format(value, depth=0):
    """Describe structure without returning vendor strings, IDs or frame contents."""
    if isinstance(value, dict):
        if depth >= 2:
            return "object"
        parts = [f"{key}={response_format(value[key], depth + 1)}"
                 for key in _FORMAT_KEYS if key in value]
        remaining = len(value) - len(parts)
        if remaining:
            parts.append(f"+{remaining}")
        outline = ", ".join(parts)
        if len(outline) > 500:
            outline = outline[:497] + "..."
        return "object{" + outline + "}"
    if isinstance(value, list):
        return "array"
    if isinstance(value, str):
        if value.startswith("##"):
            if len(value) > 65536:
                return f"## text ({len(value)} chars)"
            try:
                reader = FrameReader()
                frames = reader.feed(value.encode("ascii"))
                reader.finish()
            except (ProtocolError, UnicodeEncodeError):
                return f"## text ({len(value)} chars)"
            if len(frames) == 1:
                return f"## frame ({len(frames[0])} chars)"
            return f"## frames ({len(frames)} envelopes)"
        if depth < 2 and len(value) <= 16384 and value.lstrip().startswith(("{", "[")):
            try:
                nested = json.loads(value)
            except (ValueError, RecursionError):
                pass
            else:
                return "JSON text: " + response_format(nested, depth)
        if value.lstrip().lower().startswith(("<html", "<!doctype html")):
            return "HTML"
        return "text"
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return "unknown"


def list_format(fields):
    """Include just the short model code and the numeric room field for diagnosis."""
    details = []
    for key, pattern in (("device_type", r"[0-9]{1,2}"),
                         ("inside_temparature", r"-?[0-9]{1,4}(?:\.[0-9]{1,2})?")):
        value = fields.get(key)
        if type(value) in (str, int, float) and re.fullmatch(pattern, str(value)):
            details.append(f"{key}={value}")
    return " ".join([response_format(fields), *details])
