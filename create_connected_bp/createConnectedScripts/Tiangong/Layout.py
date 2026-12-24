# -*- coding: utf-8 -*-

from ..Shared import (ChainCogwheel, Copycats, CrankWheel, CrossConnectors, Dashboard, FluidVessel, Gearboxes,
                      InventoryPorts, ItemSilo, KineticBattery, KineticBridge, LinkedTransmitters, PulseGenerator,
                      SpeedClutches)
from ..Shared.BrassChute import BRASS_CHUTE
from . import Mechanics

PREFIX = "create_connected:"
CARDINAL = "minecraft:cardinal_direction"
FACE = Mechanics.FACE
CLOCKWISE = (0, 1, 5, 4, 2, 3)
OPPOSITE = {0: 1, 1: 0, 2: 3, 3: 2, 4: 5, 5: 4}

_AXIS = Mechanics.AXIS
_AXES = Mechanics.AXES
_FACES = Mechanics.FACES
_POSITIVE_FACE = {"x": 5, "y": 1, "z": 3}

_COG_SIZES = dict(CrankWheel.COG_SIZES)
_COG_SIZES[ChainCogwheel.ENCASED_CHAIN_COGWHEEL] = 1
_COG_SIZES.update(dict.fromkeys((
    "create:cogwheel", "create:andesite_encased_cogwheel", "create:brass_encased_cogwheel", "create:millstone",
    "create:mechanical_mixer", "create:mechanical_arm", "create:mechanical_crafter", "create:mechanical_pump",
    "create:display_board"), 1))
_COG_SIZES.update(dict.fromkeys((
    "create:large_cogwheel", "create:andesite_encased_large_cogwheel", "create:brass_encased_large_cogwheel"), 2))

_FRONT_SHAFT = frozenset(("create:creative_motor", "create:weak_creative_motor"))
_BACK_SHAFT = frozenset(("create:hand_crank", "tiangon:hand_crank", "create:mechanical_drill", "create:encased_fan",
                         "create:mechanical_bearing", "create:windmill_bearing", "create:clockwork_bearing"))
_VALVE_HANDLE = "_valve_handle"
_ENCASED_COGS = frozenset((
    "create:andesite_encased_cogwheel", "create:brass_encased_cogwheel", "create:andesite_encased_large_cogwheel",
    "create:brass_encased_large_cogwheel"))
_TOP_SHAFT_FACES = (1, 2, 4)
_NOT_KINETIC = ("item_vault", "inventory_bridge", "fluid_pipe", "pillar", "_chassis", "_bogey", "metal_girder")


class Turn(object):

    axis = "y"
    mirror = "none"

    def __init__(self, steps):
        self.turns = steps % 4

    def apply(self, face):
        named = face in _FACES
        value = _FACES.index(face) if named else face
        for _ in range(self.turns):
            value = CLOCKWISE[value]
        return _FACES[value] if named else value


def rotate(name, bits, steps):
    turn = Turn(steps)
    shape = Copycats.shapeOf(name)
    if shape:
        return Copycats.transformStates(shape, bits, turn)
    if name in Gearboxes.BLOCKS:
        return Gearboxes.transformStates(name, bits, turn)
    if name in FluidVessel.BLOCKS or name == ItemSilo.SILO:
        return FluidVessel.transformStates(bits, turn)
    if name == InventoryPorts.PORT:
        return InventoryPorts.transformPortStates(bits, turn)
    if name == PulseGenerator.BLOCK:
        return PulseGenerator.transformStates(bits, turn)
    out = dict(bits)
    for key in (FACE, CARDINAL, "create:facing"):
        if bits.get(key) in _FACES:
            out[key] = turn.apply(bits[key])
    axis = bits.get(_AXIS)
    if axis in _POSITIVE_FACE:
        out[_AXIS] = _AXES[turn.apply(_POSITIVE_FACE[axis])]
        if name == InventoryPorts.BRIDGE and _reversed(turn, axis):
            negative, positive = InventoryPorts.ATTACHED_NEGATIVE_STATE, InventoryPorts.ATTACHED_POSITIVE_STATE
            out[negative], out[positive] = bool(bits.get(positive)), bool(bits.get(negative))
        elif name == ChainCogwheel.ENCASED_CHAIN_COGWHEEL:
            _rotateChain(out, bits, axis, turn)
    return out


def _reversed(turn, axis):
    return turn.apply(_POSITIVE_FACE[axis]) % 2 == 0


def _rotateChain(out, bits, axis, turn):
    first = bool(bits.get("create:axis_along_first"))
    along = ("y" if axis == "x" else "x") if first else ("y" if axis == "z" else "z")
    out["create:axis_along_first"] = first != bool(turn.turns % 2)
    if _reversed(turn, along) and bits.get("create:part") in ("start", "end"):
        out["create:part"] = "end" if bits["create:part"] == "start" else "start"


def _beltShaftAxis(name, states):
    if name.endswith("_middle") and not states.get("create:has_shaft"):
        return None
    if name.startswith("create:sideways_"):
        return "y"
    if name.startswith("create:vertical_"):
        alongX = states.get(_AXIS) == "x"
    else:
        alongX = states.get(CARDINAL) in ("west", "east")
    return "z" if alongX else "x"


def _hasShaftTowards(row, face):
    name, states, aux = row.get("name") or "", row.get("states") or {}, row.get("aux", 0)
    along = _AXES[face]
    axis = states.get(_AXIS) or states.get("tiangon:axis")
    if name in Gearboxes.BLOCKS:
        return Gearboxes.BLOCKS[name][0] == Gearboxes.KIND_SIX_WAY or along != Gearboxes.jeAxis(name, axis)
    if name in CrossConnectors.BLOCKS:
        return CrossConnectors.passes(axis, face)
    if name in CrankWheel.WHEELS or name == KineticBridge.BRIDGE:
        return face == Mechanics.face(states, aux) ^ 1
    if name == KineticBridge.DESTINATION:
        return face == Mechanics.face(states, aux)
    if name in SpeedClutches.BLOCKS or name == KineticBattery.KINETIC_BATTERY:
        return along == _AXES[Mechanics.face(states, aux)]
    if name in _FRONT_SHAFT or name in _BACK_SHAFT or name.endswith(_VALVE_HANDLE):
        facing = states.get(FACE)
        return facing in _FACES and face == _FACES.index(facing) ^ (0 if name in _FRONT_SHAFT else 1)
    if name == "create:gearbox":
        return along != "y"
    if name == "create:gearbox_vertical":
        return along in ("y", axis)
    if name.startswith("create:") and "belt_" in name:
        return along == _beltShaftAxis(name, states)
    if along != axis or name.endswith(_NOT_KINETIC):
        return False
    if name in _ENCASED_COGS:
        return bool(states.get("create:top_shaft" if face in _TOP_SHAFT_FACES else "create:bottom_shaft"))
    return True


def _cogAxis(row):
    name, states = row.get("name"), row.get("states") or {}
    if name not in _COG_SIZES:
        return None
    if name in CrankWheel.WHEELS:
        return _AXES[Mechanics.face(states, row.get("aux", 0))]
    if name in ("create:millstone", "create:mechanical_mixer", "create:mechanical_arm"):
        return "y"
    if name == "create:mechanical_pump":
        side = states.get("minecraft:block_face")
        return _AXES[_FACES.index(side)] if side in _FACES else "y"
    if name in ("create:mechanical_crafter", "create:display_board"):
        side = states.get(CARDINAL if name == "create:mechanical_crafter" else "create:facing")
        return "x" if side in ("east", "west") else "z"
    return states.get(_AXIS)


def _wheelFacing(name, neighbours, face, look, sneak):
    preferred = CrankWheel.preferredFacing([_cogAxis(row) for row in neighbours])
    facing = CrankWheel.placementFacing(preferred, face, look, sneak)
    large = _COG_SIZES[name] == 2
    for side, row in enumerate(neighbours):
        size = _COG_SIZES.get(row.get("name"))
        if not size or _AXES[side] == _AXES[facing] or not (large or size == 2):
            continue
        axis = _cogAxis(row) if row.get("name") in CrankWheel.WHEELS else (row.get("states") or {}).get(_AXIS)
        if axis != _AXES[side]:
            return None
    return facing


def _kineticStates(name, initial, neighbours, face, look, horizontal, sneak):
    sides = [side for side, row in enumerate(neighbours) if _hasShaftTowards(row, side ^ 1)]
    axis = CrossConnectors.preferredAxis(sides)
    preferred = sides[-1] if axis else None
    if name in Gearboxes.BLOCKS:
        kind, vertical = Gearboxes.BLOCKS[name]
        states = dict(zip(Gearboxes.FLIP_STATES, Gearboxes.DEFAULT_FLIPS)) if kind == Gearboxes.KIND_BRASS else {}
        if vertical:
            states[_AXIS] = CrossConnectors.preferredAxis([side for side in sides if side > 1]) or _AXES[horizontal]
        return states
    if name in CrossConnectors.BLOCKS:
        return {_AXIS: CrossConnectors.placementAxis(axis, look, face, sneak)}
    if name == KineticBridge.BRIDGE:
        return {FACE: _FACES[KineticBridge.placementFacing(preferred, look, sneak)]}
    if name == KineticBattery.KINETIC_BATTERY:
        return {FACE: _FACES[KineticBattery.placementFacing(preferred, look, sneak)]}
    if name in SpeedClutches.BLOCKS:
        return {FACE: _FACES[SpeedClutches.placementFacing(preferred, look, sneak)]}
    if _AXIS not in initial:
        return {}
    if axis and not sneak:
        return {_AXIS: axis}
    if axis and name != ChainCogwheel.ENCASED_CHAIN_COGWHEEL:
        return {_AXIS: _AXES[face]}
    return {_AXIS: _AXES[look]}


def _forwardingStates(name, containers, face, look, horizontal, sneak):
    order = [face ^ 1, look, horizontal] + list(range(6))
    target = next((side for side in order if containers[side]), look if sneak else look ^ 1)
    if name == InventoryPorts.BRIDGE:
        return {InventoryPorts.AXIS_STATE: _AXES[target]}
    return {InventoryPorts.TARGET_STATE: ("floor", "ceiling")[target] if target < 2 else "wall",
            InventoryPorts.FACING_STATE: _FACES[horizontal if target < 2 else target]}


def _copycatStates(shape, face, look, horizontal, hit):
    side = _FACES[face]
    local = Copycats.localHit(side, hit)
    if shape == Copycats.SLAB:
        return Copycats.slabPlacement(side, local, _AXES[look])
    if shape == Copycats.BEAM:
        return {Copycats.AXIS_STATE: _AXES[look]}
    if shape == Copycats.VERTICAL_STEP:
        return {Copycats.FACING_STATE: Copycats.verticalStepFacing(side, local)}
    if shape == Copycats.BOARD:
        return {state: name == Copycats.OPPOSITE[side] for name, state in Copycats.FACE_STATES.items()}
    if shape == Copycats.STAIRS:
        high = face == 0 or (face > 1 and hit[1] > 0.5)
        return {CARDINAL: _FACES[horizontal], Copycats.VERTICAL_HALF_STATE: "top" if high else "bottom"}
    if shape == Copycats.FENCE_GATE:
        return {CARDINAL: _FACES[horizontal]}
    return {}


def place(name, initial, neighbours, containers, face, look, horizontal, hit, sneak):
    out = dict(initial)
    if "create:mode" in out:
        out["create:mode"] = "block"
    if name in CrankWheel.WHEELS:
        facing = _wheelFacing(name, neighbours, face, look, sneak)
        if facing is None:
            return None
        out[FACE] = _FACES[facing]
    elif name in FluidVessel.BLOCKS:
        clicked = neighbours[face ^ 1]
        vessel = (clicked.get("states") or {}) if clicked.get("name") in FluidVessel.BLOCKS else {}
        out[FluidVessel.AXIS_STATE] = FluidVessel.placementAxis(vessel.get(FluidVessel.AXIS_STATE), sneak, _FACES[horizontal])
    elif name in InventoryPorts.FORWARDING_BLOCKS:
        out.update(_forwardingStates(name, containers, face, look, horizontal, sneak))
    elif name == PulseGenerator.BLOCK:
        out[PulseGenerator.FACING_STATE] = _FACES[horizontal ^ 1]
    elif name == Dashboard.DASHBOARD:
        out[CARDINAL] = _FACES[horizontal if sneak else horizontal ^ 1]
    elif name == BRASS_CHUTE:
        out[FACE] = "down"
    elif name in Copycats.SHAPES:
        out.update(_copycatStates(name, face, look, horizontal, hit))
    elif name in LinkedTransmitters.BLOCKS:
        out[LinkedTransmitters.FACE_STATE] = ("ceiling", "floor")[face] if face < 2 else "wall"
        out[LinkedTransmitters.FACING_STATE] = _FACES[face if face >= 2 else horizontal]
    else:
        out.update(_kineticStates(name, out, neighbours, face, look, horizontal, sneak))
    return out
