"""Serialize user commands and confirm them with both a device receipt and a fresh status."""
import asyncio


class ControlError(Exception):
    """Only locally defined messages are surfaced to Home Assistant."""


def valid_target(value):
    return type(value) in (float, int) and 5 <= value <= 35 and value * 2 % 1 == 0


def plan(snapshot, change, value, memory):
    state = snapshot.state
    normal = {"manual", "schedule", "temporary_manual", "off"}
    if state.mode not in normal:
        raise ControlError("Reglaj indisponibil în modul raportat de termostat.")
    if change == "temperature":
        if state.mode == "off" or not valid_target(value) or not valid_target(state.target):
            raise ControlError("Temperatura trebuie să fie disponibilă, între 5 și 35 °C, în trepte de 0,5 °C.")
        if value == state.target:
            return None
        mode = "temporary_manual" if state.mode in {"schedule", "temporary_manual"} else "manual"
        return mode, value
    if change != "mode" or value not in {"manual", "schedule", "off"}:
        raise ControlError("Mod de funcționare necunoscut.")
    if value == state.mode:
        return None
    if value == "manual":
        target = memory.get("manual")
    elif value == "schedule":
        target = snapshot.scheduled
    else:
        # Off requires a numeric field on this API. Preserve the last reported
        # Off field, or carry the thermostat's current value on the first visit.
        target = memory.get("off", snapshot.current)
    if not valid_target(target):
        raise ControlError("Termostatul nu a confirmat temperatura necesară pentru acest mod.")
    return value, target


def matches(snapshot, mode, target):
    if snapshot is None or snapshot.state.mode != mode:
        return False
    if mode == "schedule":
        # The thermostat selects the active period itself. The accompanying
        # numeric field may already have been replaced by the programmed value.
        return valid_target(snapshot.state.target)
    return mode == "off" or snapshot.state.target == target


class Controller:
    def __init__(self, device, memory, save, publish, pause=asyncio.sleep):
        self.device = device
        self.memory = memory
        self.save = save
        self.publish = publish
        self.pause = pause
        self.lock = asyncio.Lock()

    def remember(self, snapshot):
        mode = snapshot.state.mode
        if mode in {"manual", "off"} and valid_target(snapshot.current):
            self.memory[mode] = snapshot.current

    async def follow_schedule(self, still_bound):
        for delay in (3, 5, 7):
            await self.pause(delay)
            if not still_bound() or self.lock.locked():
                return
            async with self.lock:
                status = await self.device.read(self.device.reference())
                if status is None:
                    continue
                if not still_bound():
                    return
                self.publish(status.state)
                if status.state.mode != "schedule":
                    return

    async def apply(self, change, value, expected_mode, expected_target):
        if self.lock.locked():
            raise ControlError("O comandă este deja în curs.")
        async with self.lock:
            before = await self.device.read(self.device.reference())
            if before is None:
                raise ControlError("Nu am putut verifica o stare actuală, în °C, a termostatului deblocat.")
            self.publish(before.state)
            self.remember(before)
            if (before.state.mode, before.state.target) != (expected_mode, expected_target):
                raise ControlError("Setarea s-a schimbat între timp. Cardul afișează acum starea citită.")
            requested = plan(before, change, value, self.memory)
            if requested is None:
                return
            mode, target = requested
            pending = self.memory.get("pending")
            if pending and list(requested) == pending:
                raise ControlError("Cererea precedentă este neconfirmată. Verifică starea înainte de a o repeta.")
            self.memory["pending"] = [mode, target]
            await self.save(dict(self.memory))
            ref = self.device.reference()
            receipt = await self.device.send(mode, target, ref)
            rejected = (receipt.get("http") != 200 or receipt.get("statu") is False
                        or receipt.get("device_matches") is False or receipt.get("reference_matches") is False)
            got_ack = False
            # Leave the command identifier intact for the untagged read used
            # by the app. A new tagged request can replace it.
            for _ in range(2):
                await self.pause(2.5)
                reply = await self.device.read()
                if matches(reply, mode, target) and reply.reference == ref:
                    got_ack = True
                    break
                if reply and (reply.state.mode, reply.state.target) != (expected_mode, expected_target) and not matches(reply, mode, target):
                    break
            after = await self.device.read(self.device.reference())
            if after is not None:
                self.publish(after.state)
                self.remember(after)
            confirmed = not rejected and got_ack and matches(after, mode, target)
            self.memory["last"] = {"confirmed": confirmed, "ack": got_ack,
                                   "http": receipt.get("http"), "statu": receipt.get("statu"),
                                   "error_code": receipt.get("error_code")}
            if confirmed:
                self.memory.pop("pending", None)
            await self.save(dict(self.memory))
            if not confirmed:
                raise ControlError("Comandă neconfirmată. Verifică modul și temperatura raportate de termostat.")
            return mode
