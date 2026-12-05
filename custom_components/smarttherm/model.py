"""Conservative state conversion; no network or device writes."""
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
import hashlib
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
    settings_source: str | None = None

    def matches_room_celsius(self, reference):
        """Compare an independent numeric app reading at the reported precision."""
        return (self.online and self.room is not None and type(reference) in (float, int)
                and self.room == reference)


def temperature_dc(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return None
    if not re.fullmatch(r"-?\d{1,5}", str(value)):
        return None
    n = int(value) / 10
    return n if lo <= n <= hi else None


LIST_READING_FIELDS = (
    "device_type", "online", "disOnOff", "temperature_unit", "temp_unit",
    "inside_temparature",
)

# The type 22 ControlAdd screen also distinguishes All Day. Other variants keep
# their original decoder. Missing fields are never replaced with the app's UI defaults.
TYPE22_MODES = {**TH_MODES, "2": "all_day"}
TYPE22_SETTINGS_FIELDS = ("work_mode", "current_temprature", "autoTemp", "th_work")
_TYPE22_CELSIUS = "type22-celsius-display"
# Older entries kept a digest of the complete display byte. Its unit bit is enough
# to retain a confirmed Celsius reading when an unrelated display bit changes.
_HEX_DIGITS = "0123456789abcdefABCDEF"
_LEGACY_CELSIUS_DIGESTS = frozenset(
    hashlib.sha256((first + second).encode()).hexdigest()
    for first in _HEX_DIGITS for second in _HEX_DIGITS if not int(second, 16) & 8
)


def with_type22_settings(room, fields, source):
    """Add reported settings from one device snapshot to independently verified room data."""
    if not room.online:
        return room
    raw_mode = fields.get("work_mode")
    mode = TYPE22_MODES.get(str(raw_mode)) if type(raw_mode) in (str, int) else None
    demand = fields.get("th_work")
    heating = {"0": False, "1": True}.get(str(demand)) if type(demand) in (str, int) else None
    target = None
    flags = fields.get("disOnOff")
    explicit_fahrenheit = (isinstance(flags, str) and re.fullmatch(r"[a-fA-F0-9]{2}", flags)
                           and int(flags, 16) & 8)
    if mode and mode != "off" and not explicit_fahrenheit:
        field = "autoTemp" if mode == "schedule" else "current_temprature"
        target = temperature_dc(fields.get(field), MIN_TEMP, MAX_TEMP)
    return replace(room, target=target, mode=mode, heating=heating, settings_source=source)


def list_device_type(value):
    """Canonical device type for an app-confirmed device-list reading."""
    if type(value) not in (int, str) or str(value) not in {"1", "2", "01", "02", "22"}:
        raise ProtocolError("unsupported_device_type")
    return str(value).zfill(2)


def type22_display_signature(fields):
    """Bind the unparsed display flags to the Celsius reading confirmed in setup."""
    flags = fields.get("disOnOff")
    if not isinstance(flags, str):
        raise ProtocolError("missing_display_flags")
    if re.fullmatch(r"[a-fA-F0-9]{2}", flags) and not int(flags, 16) & 8:
        return _TYPE22_CELSIUS
    return hashlib.sha256(flags.encode("utf-8", errors="surrogatepass")).hexdigest()


def decode_list_room(fields, expected_type, display_signature=None):
    """Read the selected member of a fresh online-filtered device list.

    The calling flow independently confirms the scale and Celsius reading before
    enabling this source for a device. Other fields have no verified meaning here.
    """
    if list_device_type(fields.get("device_type")) != expected_type:
        raise ProtocolError("unexpected_device_type")
    if expected_type == "22" and "online" not in fields:
        raise ProtocolError("unknown_availability")
    if "online" in fields:
        online = fields["online"]
        if type(online) not in (int, str, bool) or online not in (0, 1, "0", "1"):
            raise ProtocolError("unknown_availability")
        if online in (0, "0"):
            return State(None, None, None, None, False)
    flags = fields.get("disOnOff")
    if expected_type == "22":
        current_signature = type22_display_signature(fields)
        legacy_celsius = (current_signature == _TYPE22_CELSIUS and isinstance(display_signature, str)
                          and display_signature in _LEGACY_CELSIUS_DIGESTS)
        if current_signature != display_signature and not legacy_celsius:
            raise ProtocolError("unconfirmed_display_flags")
    elif flags not in (None, ""):
        if not isinstance(flags, str) or not re.fullmatch(r"[0-9a-fA-F]{2}", flags) or int(flags, 16) & 8:
            raise ProtocolError("unknown_or_non_celsius_unit")
    for key in ("temperature_unit", "temp_unit"):
        unit = fields.get(key)
        if unit not in (None, "") and (not isinstance(unit, str) or unit.strip().casefold() not in ("c", "°c", "celsius")):
            raise ProtocolError("unknown_or_non_celsius_unit")
    room = temperature_dc(fields.get("inside_temparature"), -40, 80)
    if room is None:
        raise ProtocolError("unknown_room_temperature")
    return State(room, None, None, None, True)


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
