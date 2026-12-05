"""Conservative state conversion; no network or device writes."""
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
import re
from .const import MIN_TEMP, MAX_TEMP

class ProtocolError(ValueError):
    """Response is missing evidence needed for safe interpretation."""

TH_MODES = {"0": "schedule", "1": "temporary_manual", "3": "boost", "4": "off", "5": "manual", "6": "holiday", "7": "off_boost", "8": "schedule_boost", "9": "manual_boost"}

@dataclass(frozen=True)
class State:
    room: float | None
    target: float | None
    mode: str | None
    heating: bool | None
    online: bool


def temperature_dc(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    if not re.fullmatch(r"-?\d{1,5}", str(value)):
        return None
    n = int(value) / 10
    return n if lo <= n <= hi else None


def decode_state(data, expected_id):
    """Only a complete, explicitly typed normalized JSON bean is accepted.

    This is not a universal wire decoder. Missing values never default to zero.
    Raw SmartTherm frames are intentionally not decoded without real samples.
    """
    if not isinstance(data, dict) or str(data.get("device_id", "")) != expected_id:
        raise ProtocolError("unrecognized_device_state")
    if data.get("device_type") not in ("01", "02"):
        raise ProtocolError("unsupported_device_type")
    flags = data.get("disOnOff")
    if not isinstance(flags, str) or not re.fullmatch(r"[0-9a-fA-F]{2}", flags) or int(flags, 16) & 8:
        raise ProtocolError("unknown_or_non_celsius_unit")
    if not isinstance(data.get("online"), bool):
        raise ProtocolError("unknown_availability")
    if not data["online"]:
        return State(None, None, None, None, False)
    code = data.get("work_mode")
    mode = TH_MODES.get(code) if isinstance(code, str) else None
    if not mode:
        raise ProtocolError("unknown_work_mode")
    room = temperature_dc(data.get("inside_temparature"), -40, 80)
    if room is None:
        raise ProtocolError("unknown_room_temperature")
    target_field = {"0": "autoTemp", "1": "current_temprature", "5": "current_temprature"}.get(code)
    target = temperature_dc(data.get(target_field), MIN_TEMP, MAX_TEMP) if target_field else None
    heating = {"0": False, "1": True}.get(str(data.get("th_work")))
    return State(room, target, mode, heating, True)


def validate_target(value):
    if isinstance(value, bool):
        raise ValueError("Invalid target temperature")
    try:
        n = Decimal(str(value))
        if not n.is_finite() or not Decimal(str(MIN_TEMP)) <= n <= Decimal(str(MAX_TEMP)) or n % Decimal("0.5") != 0:
            raise ValueError("Use 5–35 °C, increments of 0.5 °C")
        return float(n)
    except (InvalidOperation, TypeError) as exc:
        raise ValueError("Invalid target temperature") from exc

class DemoDevice:
    """A deterministic simulation. Never accesses the network."""
    def __init__(self):
        self.state = State(18.5, 20.0, "manual", True, True)
    def _apply(self, **changes):
        s = replace(self.state, **changes)
        self.state = replace(s, heating=(s.mode != "off" and s.room < s.target))
        return self.state
    def set_target(self, value):
        return self._apply(target=validate_target(value))
    def set_mode(self, mode):
        if mode not in ("manual", "schedule", "off"):
            raise ValueError("Unsupported demo mode")
        return self._apply(mode=mode)
