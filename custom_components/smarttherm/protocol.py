"""Private setup diagnostics. Only known field names and data types are shown."""
import json
import re

from .model import ProtocolError


def inspect_frame(text):
    if not isinstance(text, str) or not text.isascii() or not text.startswith("##") or len(text) < 5:
        raise ProtocolError("unknown_frame")
    try:
        length = int(text[2:4], 16)
    except ValueError:
        raise ProtocolError("invalid_frame_length") from None
    if length != len(text) or length < 5:
        raise ProtocolError("invalid_frame_length")
    return {"length": length, "message_type": text[4]}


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
            try:
                header = inspect_frame(value)
            except ProtocolError:
                return f"## text ({len(value)} chars)"
            return f"## frame ({header['length']} chars)"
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
