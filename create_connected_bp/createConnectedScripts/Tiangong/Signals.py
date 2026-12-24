# -*- coding: utf-8 -*-

from ..Shared import LinkedTransmitters, PulseGenerator

FIRST = LinkedTransmitters.COMPONENT + ":freqFirst"
LAST = LinkedTransmitters.COMPONENT + ":freqLast"
DURATION = LinkedTransmitters.COMPONENT + ":pressTicks"
PROGRAM = PulseGenerator.COMPONENT + ":program"
RUNTIME = PulseGenerator.COMPONENT + ":runtime"
ANALOG = "AnalogLeverComponent:state"
DELAY = "AnalogLeverComponent:lastChange"
_INPUT = "_input"
_RECONFIGURED = "_reconfigured"

_AIR = "minecraft:air"
_HONEYCOMB = "minecraft:honeycomb"
_WRENCH = "create:wrench"
_LINKED_CONTROLLER = "create:linked_controller"
_ANALOG_DELAY = 15


def _itemName(value):
    value = value or {}
    return value.get("newItemName") or value.get("itemName") or _AIR


def strength(name, bits):
    if name == LinkedTransmitters.ANALOG_LEVER:
        return max(0, min(15, int(bits.get(LinkedTransmitters.POWER_STATE, 0))))
    return 15 if bits.get(LinkedTransmitters.POWERED_STATE) else 0


def frequency(fields):
    from ..CreateSDK.ItemData import deserializeItemDict

    return tuple(deserializeItemDict(fields[key]) if fields.get(key) else None for key in (FIRST, LAST))


def switch(name, bits, fields, hit, held, reverse):
    from ..CreateSDK.DualSlots import hit as dualHit
    from ..CreateSDK.ItemData import encode as encodeNative, serializeItemDict
    from ..CreateSDK.LinkedTransmitterServer import _frequencyItem, isAxe

    face, facing = bits.get(LinkedTransmitters.FACE_STATE), bits.get(LinkedTransmitters.FACING_STATE)
    if face not in LinkedTransmitters.FACES or facing not in LinkedTransmitters.HORIZONTAL:
        return None, None
    analog = name == LinkedTransmitters.ANALOG_LEVER
    itemName, locked = _itemName(held), bool(bits.get(LinkedTransmitters.LOCKED_STATE))
    if itemName == _LINKED_CONTROLLER:
        return None, None
    target = LinkedTransmitters.clickTarget(name, face, facing, hit, dualHit or None)
    if target in LinkedTransmitters.SLOTS and not reverse and not locked and itemName != _WRENCH:
        chosen = _frequencyItem(encodeNative(held)) if itemName != _AIR else None
        fields[FIRST if target == LinkedTransmitters.FIRST else LAST] = serializeItemDict(chosen) if chosen else ""
        return {}, None
    if itemName == _HONEYCOMB and not locked:
        return {LinkedTransmitters.LOCKED_STATE: True}, "wax_on"
    if locked and isAxe(itemName, (held or {}).get("newAuxValue", 0)):
        return {LinkedTransmitters.LOCKED_STATE: False}, "wax_off"
    if target == LinkedTransmitters.BASE:
        return _moveAnalog(name, bits, fields, reverse) if analog else _press(name, bits, fields, reverse), None
    return {} if locked else None, None


def _moveAnalog(name, bits, fields, reverse):
    current = fields.get(ANALOG, strength(name, bits))
    target = max(0, min(15, int(current) + (-1 if reverse else 1)))
    if target != current:
        fields[ANALOG], fields[DELAY] = target, _ANALOG_DELAY
    return {}


def _press(name, bits, fields, reverse):
    powered = bool(bits.get(LinkedTransmitters.POWERED_STATE))
    kind = LinkedTransmitters.BUTTON_OF.get(name)
    if reverse or (kind is not None and powered):
        return {}
    if kind is not None:
        fields[DURATION] = kind.pressTicks
    return {LinkedTransmitters.POWERED_STATE: not powered}


def release(bits, fields):
    if not bits.get(LinkedTransmitters.POWERED_STATE):
        return {}
    ticks = max(0, int(fields.get(DURATION, 0)) - 1)
    fields[DURATION] = ticks
    return {} if ticks else {LinkedTransmitters.POWERED_STATE: False}


def convert(name, states, playerFacing):
    return LinkedTransmitters.converted(name, states, playerFacing)


def revert(name, states):
    base = LinkedTransmitters.baseOf(name)
    if base is None:
        return None
    face, facing = states.get(LinkedTransmitters.FACE_STATE, "floor"), states.get(LinkedTransmitters.FACING_STATE, "north")
    if base == LinkedTransmitters.MAIN_ANALOG_LEVER:
        return base, {LinkedTransmitters.FACE_STATE: face, LinkedTransmitters.FACING_STATE: facing,
                      LinkedTransmitters.POWER_STATE: 0}
    if base == LinkedTransmitters.VANILLA_LEVER:
        return base, LinkedTransmitters.toVanillaLever(face, facing, bool(states.get(LinkedTransmitters.POWERED_STATE)))
    return base, LinkedTransmitters.toVanillaButton(face, facing, False)


def _machineOf(fields):
    machine = PulseGenerator.Machine(PulseGenerator.parseProgram(fields.get(PROGRAM, "")))
    PulseGenerator.unpackRuntime(machine, fields.get(RUNTIME, ""))
    return machine


def pulse(bits, fields, back, side):
    from ..Server.PulseGenerator import _external

    machine, side = _machineOf(fields), bool(side)
    reconfigured = fields.pop(_RECONFIGURED, False)
    if _INPUT in fields:
        machine.reconfigured = bool(reconfigured)
        PulseGenerator.align(machine, fields[_INPUT], bool(bits.get(PulseGenerator.RESET_STATE)))
        if (not machine.reconfigured and PulseGenerator.resting(machine)
                and (machine.lastBack, machine.lastSide) == (back, side)):
            return {}
    else:
        PulseGenerator.align(machine, back, side)
    PulseGenerator.step(machine, back, side)
    level = _external(machine)
    fields[RUNTIME], fields[_INPUT] = PulseGenerator.packRuntime(machine), back
    return {PulseGenerator.SIGNAL_STATE: level, PulseGenerator.POWERED_STATE: back > 0, PulseGenerator.RESET_STATE: side}


def showProgram(rows, token, callback):
    from ..Client.PulseGeneratorUi import PulseGeneratorUi

    PulseGeneratorUi.pushScreen("", {"rows": rows, "movingSubmit": lambda values: callback(token, values)})


def setProgram(fields, rows):
    from ..Server.PulseGenerator import _validRows

    if not _validRows(None, None, rows):
        return False
    machine = _machineOf(fields)
    machine.setProgram(PulseGenerator.normalize(rows))
    fields[PROGRAM] = PulseGenerator.serializeProgram(machine.program)
    fields[RUNTIME] = PulseGenerator.packRuntime(machine)
    fields[_RECONFIGURED] = machine.reconfigured
    return True


def dashboard(bits, fields, item, wrench, sneaking=False):
    from ..CreateSDK.ItemData import encode as encodeNative
    from ..Server import Dashboard as World
    from ..Shared import Dashboard

    name = _itemName(item)
    if sneaking and (wrench or name != _AIR):
        return None
    if wrench:
        return {Dashboard.OPEN_STATE: not bits.get(Dashboard.OPEN_STATE, True)}
    prefix, lines = Dashboard.COMPONENT + ":", []
    written = any(fields.get(prefix + "line%d" % index) for index in range(Dashboard.LINES))
    if name == _AIR:
        lines = [u""] * Dashboard.LINES
    elif name == Dashboard.CLIPBOARD:
        lines = World._clipboardLines(encodeNative(item))
    elif name == Dashboard.NAME_TAG:
        custom = World.compFactory.CreateItem(World.levelId).GetCustomName(encodeNative(item))
        if not custom:
            return None
        lines = [custom]
    elif Dashboard.dyeOf(name) is not None:
        if written:
            fields[prefix + "color"] = str(Dashboard.dyeOf(name))
    elif name in (Dashboard.GLOW_INK_SAC, Dashboard.INK_SAC):
        if written:
            fields[prefix + "glowing"] = name == Dashboard.GLOW_INK_SAC
    else:
        return None
    for index, text in enumerate(lines[:Dashboard.LINES]):
        fields[prefix + "line%d" % index] = World._fit(text)
    return {}


def dashboardTip(playerId, edits):
    from ..Server import Dashboard as World
    from ..Shared import Dashboard

    if Dashboard.OPEN_STATE in edits:
        text = Dashboard.ACTIVATE_HUD if edits[Dashboard.OPEN_STATE] else Dashboard.DEACTIVATE_HUD
        World.compFactory.CreateGame(World.levelId).SetOneTipMessage(playerId, World._stored(text))
