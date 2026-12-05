"""Frame header inspection only; no inferred thermostat payload layout."""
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
