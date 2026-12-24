# -*- coding: utf-8 -*-

from ..Shared import (BrassChute, ChainCogwheel, CrankWheel, Dashboard, Gearboxes, InventoryPorts, KineticBattery,
                      KineticBridge, LinkedTransmitters, ShearPin, SpeedClutches)
from ..Shared.Brake import BRAKE, SMOKE_SETTING
from ..Shared.InvertedTransmissions import BASE_BLOCKS as INVERTED_BLOCKS
from ..Shared.OverstressClutch import OVERSTRESS_CLUTCH
from . import Mechanics, Routing, Signals

_AXIS = Mechanics.AXIS
_SIX_WAY_PARTS = CrankWheel.WHEELS | frozenset((KineticBridge.BRIDGE, KineticBridge.DESTINATION))
_CLUTCH_PARTS = frozenset(SpeedClutches.BLOCKS) | frozenset(INVERTED_BLOCKS) | frozenset((
    KineticBattery.KINETIC_BATTERY, BRAKE, OVERSTRESS_CLUTCH))
_WHOLE_PARTS = {ChainCogwheel.ENCASED_CHAIN_COGWHEEL: "encased_cogwheel", ShearPin.SHEAR_PIN: "shear_pin"}
_CHUTE_MESHES = {"normal": "chute_diagonal", "intersection": "chute_diagonal_intersection",
                 "encased": "chute_diagonal_encased"}
_CHUTE_ANGLES = {3: 0.0, 4: 90.0, 2: 180.0, 5: 270.0}
_AXIS_SIGN = {"x": 1.0, "y": 1.0, "z": -1.0}


def statesFromAux(name, aux):
    from ..CreateSDK.ClientKinetics import getBlockStatesFromAux

    return getBlockStatesFromAux(name, aux) or {}


def part(name, bits, aux, pos, fields):
    if name in Gearboxes.BLOCKS:
        return _gearbox(name, bits, pos)
    if name == LinkedTransmitters.ANALOG_LEVER:
        return _analogLever(bits, fields)
    facing = Mechanics.face(bits, aux)
    if name == BrassChute.BRASS_CHUTE:
        mesh = _CHUTE_MESHES.get(bits.get("create:shape", "normal"))
        return (mesh, {"py": _CHUTE_ANGLES[facing]}, {}) if mesh and facing in _CHUTE_ANGLES else None
    if name in _SIX_WAY_PARTS:
        return _sixWayPart(name, facing, pos)
    if name not in _CLUTCH_PARTS and name not in _WHOLE_PARTS:
        return None
    directional = name in SpeedClutches.BLOCKS or name == KineticBattery.KINETIC_BATTERY
    axis = SpeedClutches.AXIS_OF[facing] if directional else bits.get(_AXIS, "z")
    blockFace, xRot, zRot = SpeedClutches.clutchPose(SpeedClutches.AXIS_FACES[axis][1])
    phase = -Gearboxes.phaseOffset(axis, pos)
    pose = {"px": xRot, "py": {1: -phase, 2: phase}.get(blockFace, 0.0), "pz": zRot - (phase if blockFace == 0 else 0.0)}
    if name in _WHOLE_PARTS:
        return _WHOLE_PARTS[name], pose, {"spin": ("", _AXIS_SIGN[axis])}
    return "clutch", pose, _clutchHalves(name, bits, facing, axis)


def _gearbox(name, bits, pos):
    kind, vertical = Gearboxes.BLOCKS[name]
    phaseX, phaseY, phaseZ = Gearboxes.phases(pos)
    if vertical and kind != Gearboxes.KIND_SIX_WAY:
        cross = bits.get(_AXIS, "z") == "x"
        sides, sign = (("west", "east"), -1.0) if cross else (("north", "south"), 1.0)
        along = Gearboxes.phaseOffset("x" if cross else "z", pos)
        return ("gearbox_vertical", {"vertical": -90.0 if cross else 0.0, "y1": phaseY, "y2": phaseY, "z1": along, "z2": along},
                {"y1": ("up", 1.0), "y2": ("down", 1.0), "z1": (sides[0], sign), "z2": (sides[1], sign)})
    pose = {"x1": phaseX, "x2": phaseX, "z1": phaseZ, "z2": phaseZ}
    rates = {"x1": ("east", 1.0), "x2": ("west", 1.0), "z1": ("north", 1.0), "z2": ("south", 1.0)}
    if kind != Gearboxes.KIND_SIX_WAY:
        return "gearbox", pose, rates
    pose.update(y1=phaseY, y2=phaseY)
    rates.update(y1=("up", 1.0), y2=("down", 1.0))
    return "six_way_gearbox", pose, rates


def _clutchHalves(name, bits, facing, axis):
    sign = _AXIS_SIGN[axis]
    low, high = ("", sign), ("", sign)
    if name in SpeedClutches.BLOCKS and bits.get(SpeedClutches.UNCOUPLED_STATE):
        low, high = (("input", sign), ("output", sign)) if facing & 1 else (("output", sign), ("input", sign))
    elif name in INVERTED_BLOCKS or name == OVERSTRESS_CLUTCH:
        low, high = ("-1", sign), ("1", sign)
    elif name == KineticBattery.KINETIC_BATTERY:
        complete = KineticBattery.stageComplete(bool(bits.get(KineticBattery.POWERED_STATE)),
                                                int(bits.get(KineticBattery.LEVEL_STATE, 0)))
        negative, positive = SpeedClutches.AXIS_FACES[axis]
        low = ("", sign * KineticBattery.modifier(facing, complete, negative))
        high = ("", sign * KineticBattery.modifier(facing, complete, positive))
    return {"low": low, "high": high}


def _sixWayPart(name, facing, pos):
    axis = SpeedClutches.AXIS_OF[facing]
    phase = Gearboxes.phaseOffset(axis, pos) * (-1.0 if facing & 1 else 1.0)
    pose = {"px": {2: 90.0, 3: -90.0}.get(facing, 0.0), "py": 0.0, "pz": {0: 180.0, 4: 90.0, 5: -90.0}.get(facing, 0.0),
            "gear": 11.25 if name == CrankWheel.LARGE_CRANK_WHEEL and not phase else 0.0}
    if axis == "z":
        pose["pz"] += phase if facing == 2 else -phase
    else:
        pose["py"] = -phase if axis == "y" else phase
    return name.split(":", 1)[1], pose, {"spin": ("", _AXIS_SIGN[axis] * (1.0 if facing & 1 else -1.0))}


def _analogLever(bits, fields):
    from ..CreateSDK.LinkDisplay import molangValues

    orientation = _transmitterOrientation(bits)
    if orientation is None:
        return None
    level = fields.get(Signals.ANALOG, bits.get(LinkedTransmitters.POWER_STATE, 0))
    values = dict(molangValues(orientation[0], orientation[1], level))
    return "analog_lever", {"analog": 1.0, "ax": values["variable.al_pitch"], "ay": values["variable.al_yaw"],
                            "lever": float(level)}, {}


def _transmitterOrientation(bits):
    face, facing = bits.get(LinkedTransmitters.FACE_STATE), bits.get(LinkedTransmitters.FACING_STATE)
    return (face, facing) if face in LinkedTransmitters.FACES and facing in LinkedTransmitters.HORIZONTAL else None


def _text(value):
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else (value or u"")


def dashboard(bits, fields):
    from ..CreateSDK.DisplayText import textWidth

    prefix = Dashboard.COMPONENT + ":"
    facing = Dashboard.FACINGS.get(bits.get("minecraft:cardinal_direction"), fields.get(prefix + "facing"))
    if facing not in Dashboard.OFFSETS:
        return (), None
    lines = [_text(fields.get(prefix + "line%d" % index)) for index in range(Dashboard.LINES)]
    color = fields.get(prefix + "color", "white")
    tint = Dashboard.textColor(color, fields.get(prefix + "glowing", False))
    scale, rotation = Dashboard.boardScale(), Dashboard.boardRotation(facing)
    boards = [(index, line, Dashboard.lineCenter(facing, index), rotation, scale, tint)
              for index, line in enumerate(Dashboard.screenLine(line, textWidth) for line in lines) if line]
    status = Dashboard.statusLine(lines, color) if bits.get(Dashboard.OPEN_STATE, True) else None
    return boards, (facing, status) if status else None


def icons(name, bits, fields):
    if name in LinkedTransmitters.BLOCKS:
        return _frequencyIcons(bits, fields)
    if name == InventoryPorts.BRIDGE:
        return _filterIcons(bits, fields)
    return []


def _frequencyIcons(bits, fields):
    from ..Client.LinkedTransmitters import displayTransform
    from ..CreateSDK.ClientFilterDisplay import isBlockItem

    orientation = _transmitterOrientation(bits)
    if orientation is None:
        return []
    out = []
    for slot, item in enumerate(Signals.frequency(fields)):
        if not item or not item.get("newItemName"):
            continue
        block = isBlockItem(item["newItemName"], item.get("newAuxValue", 0))
        pose = displayTransform((0, 0, 0), orientation[0], orientation[1], slot == 0,
                                bool(bits.get(LinkedTransmitters.LOCKED_STATE)), block)
        out.append((slot, item, pose, block))
    return out


def _filterIcons(bits, fields):
    from ..Client.InventoryBridges import _displayItem
    from ..CreateSDK.ClientFilterDisplay import displayTransform, isBlockItem
    from ..CreateSDK.Faces import sidedSlotCenter

    out = []
    for side, key in zip(InventoryPorts.axisEnds(bits[InventoryPorts.AXIS_STATE]), Routing.FILTERS):
        data = fields.get(key) or {}
        item, aux = data.get("filterItem"), data.get("filterAux", 0)
        if not item:
            continue
        origin = tuple(mine - theirs for mine, theirs in zip(InventoryPorts.bridgeSlotCenter(side), sidedSlotCenter(side)))
        block = isBlockItem(item, aux)
        shown = _displayItem((item, aux, data.get("filterCustomData", "")))
        out.append((side, shown, displayTransform(origin, side, "south", block), block))
    return out


def displayDrop(eid, active):
    from ..CreateSDK.ClientFilterDisplay import registerDisplayDrop, unregisterDisplayDrop

    if active:
        registerDisplayDrop(eid)
    else:
        unregisterDisplayDrop(eid)


def _view(name, bits, aux, fields):
    data = Mechanics.panelView(name, bits, aux, fields)
    if name == InventoryPorts.BRIDGE:
        prefix = InventoryPorts.BRIDGE_COMPONENT + ":"
        data[prefix + "axis"] = bits[InventoryPorts.AXIS_STATE]
        for side, key in zip(("negative", "positive"), Routing.FILTERS):
            data[prefix + side + "Item"] = (fields.get(key) or {}).get("filterItem", "")
    elif name in LinkedTransmitters.BLOCKS:
        prefix = LinkedTransmitters.COMPONENT + ":"
        data.update({prefix + "face": bits.get(LinkedTransmitters.FACE_STATE),
                     prefix + "facing": bits.get(LinkedTransmitters.FACING_STATE),
                     prefix + "locked": bool(bits.get(LinkedTransmitters.LOCKED_STATE))})
    return data


def valueBoxes(panel, name, bits, aux, fields, face, hit, sneaking, carried):
    from ..CreateSDK.ValueBoxMath import opsToQuat, textBoardEuler

    entry = panel.Catalog.externalEntry(name)
    if entry is None:
        return [], [], []
    view = panel.MovingView(name, aux, bits, _view(name, bits, aux, fields))
    tips, frames, labels = [], [], []
    shown = panel.Resolve.resolve(entry, view, face, hit, panel.Spec.Ctx(sneaking, carried), tips)[0]
    for spec in entry.boxes:
        box = shown.get(spec.key)
        if box:
            frames.append((spec.key, box.worldPos, opsToQuat(spec.rotate(view, face)), box.scale, box.frame, box.icon))
        if not _writesNumber(panel, spec, view, face, carried):
            continue
        center = spec.offset(view, face)
        if center is None:
            continue
        text = spec.scroll.text(view)
        labels.append((u"§啊" + _text(text), center, textBoardEuler(spec.rotate(view, face)),
                       panel.Scroll.boardScale(text) / panel.Scroll.boardScale("00")))
    return labels, frames, tips


def _writesNumber(panel, spec, view, face, carried):
    if spec.kind != panel.Spec.SCROLL or spec.scroll is None or not spec.active(view):
        return False
    if spec.needsWrench and carried != panel.Spec.WRENCH:
        return False
    return not spec.sided or bool(spec.sideActive(view, face))


def brakeSmoke(pos, dimension):
    from ..CreateSDK.ClientSettings import inFxRange, isEnabled

    return isEnabled(SMOKE_SETTING) and inFxRange(pos, dimension)
