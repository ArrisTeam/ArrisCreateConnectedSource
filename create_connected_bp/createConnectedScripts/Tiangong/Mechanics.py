# -*- coding: utf-8 -*-

from ..Shared import (Brake, ChainCogwheel, CrankWheel, CrossConnectors, Gearboxes, InvertedTransmissions, KineticBattery,
                      KineticBridge, OverstressClutch, ShearPin, SpeedClutches)

FACE = "minecraft:facing_direction"
AXIS = "create:axis"
CHARGED = "create:charged"
AXES = Gearboxes.AXIS_OF
FACES = KineticBridge.FACE_NAMES
OFFSETS = KineticBridge.OFFSETS

SETTING = KineticBridge.COMPONENT + ":setting"
CHARGE = KineticBattery.COMPONENT + ":charge"
DISCHARGE = KineticBattery.COMPONENT + ":direction"
THRESHOLD = SpeedClutches.COMPONENT + ":threshold"
DIRECTION = SpeedClutches.COMPONENT + ":direction"
CLUTCH = OverstressClutch.COMPONENT + ":clutchState"
DELAY = OverstressClutch.COMPONENT + ":delay"
MAX_DELAY = OverstressClutch.COMPONENT + ":maxDelay"
_CLUTCH_POWERED = OverstressClutch.COMPONENT + ":powered"
_BRAKE_POWERED = Brake.COMPONENT + ":powered"
_PIN = "_pin"
_LAST_SPEED = "_lastSpeed"

_CRANK_CAPACITY = 8.0
_POSITIVE_FACE = {"y": 1, "z": 3, "x": 5}

SETTINGS = {
    KineticBattery.KINETIC_BATTERY: ("rotation_direction", DISCHARGE),
    SpeedClutches.FREEWHEEL: ("rotation_direction", DIRECTION),
    SpeedClutches.CENTRIFUGAL: ("speed_threshold", THRESHOLD),
    OverstressClutch.OVERSTRESS_CLUTCH: ("uncouple_delay", MAX_DELAY),
    KineticBridge.BRIDGE: ("stress_impact", SETTING),
}


def face(states, aux=0):
    value = states.get(FACE)
    if value in FACES:
        return FACES.index(value)
    return KineticBridge.facingFromAux(value if isinstance(value, int) else aux) or 0


def _towards(facing, speed):
    return speed if facing & 1 else -speed


def gearbox(name, states):
    axis = Gearboxes.jeAxis(name, states.get(AXIS))
    flips = Gearboxes.flipsFromStates(states)
    sixWay = Gearboxes.BLOCKS[name][0] == Gearboxes.KIND_SIX_WAY
    sides = [side for side in range(6) if sixWay or AXES[side] != axis]
    hub = sides[0]
    ports = [(FACES[side], AXES[side], [OFFSETS[side]]) for side in sides]
    ratios = [(FACES[hub], FACES[side], Gearboxes.modifier(name, axis, flips, side, hub)) for side in sides[1:]]
    return ports, ratios


def _crossPorts(axis):
    return [(line, line, [OFFSETS[side] for side in SpeedClutches.AXIS_FACES[line]]) for line in "xyz" if line != axis], []


def _exportCrankWheel(entry, name, facing, crank):
    entry["name"] = "create:large_cogwheel" if CrankWheel.COG_SIZES[name] == 2 else "create:cogwheel"
    entry["create_shaft_faces"] = [OFFSETS[CrankWheel.backSide(facing)]]
    if crank:
        entry["tg_generator"] = (_CRANK_CAPACITY, _towards(facing, float(crank)))


def _exportBattery(entry, facing, fields, powered):
    done = KineticBattery.stageComplete(powered, KineticBattery.crudeLevel(float(fields.get(CHARGE, 0.0))))
    entry["create_shaft_faces"] = [OFFSETS[side] for side in range(6) if KineticBattery.modifier(facing, done, side)]
    entry["create_impact"] = KineticBattery.stressImpact(powered, done)
    capacity = KineticBattery.stressCapacity(powered, done)
    if capacity:
        speed = KineticBattery.generatedSpeed(powered, done, fields.get(DISCHARGE, KineticBattery.DEFAULT_DIRECTION))
        entry["tg_generator"] = (capacity, _towards(facing, speed))


def export(name, states, aux, fields, powered, crank, source):
    facing = face(states, aux)
    entry = {"name": "create:shaft", "states": {AXIS: states.get(AXIS, "z")}}
    if name in Gearboxes.BLOCKS:
        entry["tg_ports"] = gearbox(name, states)
    elif name in CrossConnectors.BLOCKS:
        entry["tg_ports"] = _crossPorts(entry["states"][AXIS])
    elif name == ChainCogwheel.ENCASED_CHAIN_COGWHEEL:
        entry.update(name=ChainCogwheel.BASE_BLOCK, tg_chain_cog=True, states=dict(states))
    elif name in InvertedTransmissions.BASE_BLOCKS:
        entry["name"] = InvertedTransmissions.BASE_BLOCKS[name]
        entry["create_powered"] = InvertedTransmissions.chargedFor(powered)
    elif name == Brake.BRAKE:
        entry["create_impact"] = Brake.stressFor(powered)
    elif name == OverstressClutch.OVERSTRESS_CLUTCH:
        entry["tg_split_ratio"] = 0.0 if states.get(CHARGED) else 1.0
    elif name == ShearPin.SHEAR_PIN:
        return entry
    else:
        entry["states"][AXIS] = AXES[facing]
        if name in CrankWheel.WHEELS:
            _exportCrankWheel(entry, name, facing, crank)
        elif name in SpeedClutches.BLOCKS:
            if states.get(SpeedClutches.UNCOUPLED_STATE):
                entry["tg_ports"] = ([("input", AXES[facing], [OFFSETS[facing ^ 1]]),
                                      ("output", AXES[facing], [OFFSETS[facing]])], [])
        elif name == KineticBridge.BRIDGE:
            entry["create_shaft_faces"] = [OFFSETS[facing ^ 1]]
            entry["create_impact"] = KineticBridge.stressMultiplier(fields.get(SETTING, KineticBridge.DEFAULT_SETTING))
        elif name == KineticBridge.DESTINATION:
            entry["create_shaft_faces"] = [OFFSETS[facing]]
            if source:
                setting, rpm = source
                entry["tg_generator"] = (KineticBridge.stressMultiplier(setting), float(rpm))
        elif name == KineticBattery.KINETIC_BATTERY:
            _exportBattery(entry, facing, fields, powered)
        else:
            return None
    return entry


def _advanceBattery(fields, result, powered):
    charge = fields.get(CHARGE, 0.0)
    speed, stalled = result.get("theoreticalSpeed", 0.0), result.get("overStressed", False)
    if speed and not stalled:
        done = KineticBattery.stageComplete(powered, KineticBattery.crudeLevel(charge))
        generated = KineticBattery.generatedSpeed(powered, done, fields.get(DISCHARGE, KineticBattery.DEFAULT_DIRECTION))
        charge = KineticBattery.tickCharge(charge, powered, speed, result.get("networkStress", 0.0),
                                           result.get("networkCapacity", 0.0), generated)
        fields[CHARGE] = charge
    return {KineticBattery.LEVEL_STATE: KineticBattery.crudeLevel(charge), KineticBattery.POWERED_STATE: bool(powered)}


def _advanceOverstressClutch(states, fields, stalled, powered):
    default = OverstressClutch.UNCOUPLED if states.get(CHARGED) else OverstressClutch.COUPLED
    state, delay, _action = OverstressClutch.tick(fields.get(CLUTCH, default), powered, stalled, fields.get(DELAY, 0),
                                                  fields.get(MAX_DELAY, OverstressClutch.MIN_DELAY))
    fields.update({CLUTCH: state, DELAY: delay, _CLUTCH_POWERED: bool(powered)})
    return {OverstressClutch.POWERED_STATE: bool(powered), CHARGED: state == OverstressClutch.UNCOUPLED}


def _advanceShearPin(fields, stalled, roll):
    pending, shear = ShearPin.countdown(fields.get(_PIN), stalled, roll)
    if pending is None:
        fields.pop(_PIN, None)
    else:
        fields[_PIN] = pending
    return shear


def advance(name, states, fields, result, powered, roll=0):
    stalled = result.get("overStressed", False)
    edits = {}
    if name == KineticBattery.KINETIC_BATTERY:
        edits = _advanceBattery(fields, result, powered)
    elif name in SpeedClutches.BLOCKS:
        lastSpeed, speed = fields.get(_LAST_SPEED), result.get("theoreticalSpeed", 0.0)
        fields[_LAST_SPEED] = speed
        uncoupled = SpeedClutches.judge(
            name, lastSpeed, speed, stalled, bool(states.get(SpeedClutches.UNCOUPLED_STATE)),
            fields.get(THRESHOLD, SpeedClutches.DEFAULT_THRESHOLD), fields.get(DIRECTION, SpeedClutches.DEFAULT_DIRECTION))
        if uncoupled is not None:
            edits[SpeedClutches.UNCOUPLED_STATE] = uncoupled
    elif name == OverstressClutch.OVERSTRESS_CLUTCH:
        edits = _advanceOverstressClutch(states, fields, stalled, powered)
    elif name == ShearPin.SHEAR_PIN:
        return edits, _advanceShearPin(fields, stalled, roll)
    elif name in InvertedTransmissions.BASE_BLOCKS:
        edits[CHARGED] = InvertedTransmissions.chargedFor(powered)
    elif name == Brake.BRAKE:
        edits[CHARGED] = bool(powered)
        fields[_BRAKE_POWERED] = bool(powered)
    return edits, False


def wrenchVariant(name, states, side, reverse):
    if reverse:
        return (CrossConnectors.CROSS_CONNECTOR, {AXIS: states[AXIS]}) if name in CrossConnectors.ENCASED else None
    if name not in Gearboxes.BLOCKS or Gearboxes.BLOCKS[name][0] == Gearboxes.KIND_BRASS:
        return None
    axis, pivot = Gearboxes.jeAxis(name, states.get(AXIS)), AXES[side]
    if axis == pivot:
        return None
    turned = next(other for other in "xyz" if other not in (axis, pivot))
    target, createAxis = Gearboxes.placementFor(Gearboxes.BLOCKS[name][0], turned)
    bits = {"create:mode": "block"}
    if createAxis:
        bits[AXIS] = createAxis
    return target, bits


def adjust(name, states, fields, side, reverse):
    if not reverse and name in (Gearboxes.BRASS, Gearboxes.VERTICAL_BRASS):
        flips = Gearboxes.toggledFlips(side, Gearboxes.jeAxis(name, states.get(AXIS)), Gearboxes.flipsFromStates(states))
        if flips:
            return dict(zip(Gearboxes.FLIP_STATES, flips)), None
    return None, None


def panelView(name, states, aux, fields):
    view = dict(fields)
    if name == OverstressClutch.OVERSTRESS_CLUTCH:
        view["ThreeFacingComponent:facing"] = _POSITIVE_FACE.get(states.get(AXIS), -1)
    else:
        view["SixFacingComponent:facing"] = face(states, aux)
    return view


def writeSetting(name, fields, key, value):
    setting, field = SETTINGS.get(name, (None, None))
    if setting is None or key != setting:
        return False
    if name == KineticBattery.KINETIC_BATTERY:
        value = KineticBattery.CLOCKWISE if value < 0 else KineticBattery.COUNTER_CLOCKWISE
    elif name == SpeedClutches.FREEWHEEL:
        value = SpeedClutches.CLOCKWISE if value < 0 else SpeedClutches.COUNTER_CLOCKWISE
    elif name == SpeedClutches.CENTRIFUGAL:
        value = SpeedClutches.clampThreshold(value)
    elif name == KineticBridge.BRIDGE:
        value = max(0, min(KineticBridge.MAX_SETTING, int(value)))
    else:
        value = OverstressClutch.clampDelay(value)
        fields[DELAY] = max(0, min(fields.get(DELAY, 0), value))
    fields[field] = value
    return True


def resetTrip(states, fields, stalled):
    default = OverstressClutch.UNCOUPLED if states.get(CHARGED) else OverstressClutch.COUPLED
    if not OverstressClutch.canReset(fields.get(CLUTCH, default), stalled):
        return None
    fields.update({CLUTCH: OverstressClutch.COUPLED, DELAY: 0})
    return {CHARGED: False}


def refreshWorldBattery(entity):
    from ..Server.KineticBattery import _applyKinetics, setCharge

    comp = entity.getComponent(KineticBattery.COMPONENT)
    if comp is None:
        return False
    if comp.level != KineticBattery.crudeLevel(comp.charge):
        setCharge(entity, comp.charge)
    comp.shownCharge = KineticBattery.chargeHours(comp.charge)
    _applyKinetics(entity, comp)
    return True
