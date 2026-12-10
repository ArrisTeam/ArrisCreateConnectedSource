# -*- coding: utf-8 -*-

NAMESPACE = "create_connected"
KINETIC_BATTERY = NAMESPACE + ":kinetic_battery"
CHARGED_BATTERY = NAMESPACE + ":charged_kinetic_battery"
COMPONENT = "CreateConnectedKineticBatteryComponent"
DISPLAY_SOURCE = NAMESPACE + ":kinetic_battery"
LEVEL_STATE = NAMESPACE + ":level"
POWERED_STATE = NAMESPACE + ":powered"
LEVELS = 5

TICKS_PER_HOUR = 3600 * 20
CAPACITY_SU_HOURS = 512.0
MAX_CHARGE = CAPACITY_SU_HOURS * TICKS_PER_HOUR
CHARGE_THRESHOLD = 1.0 * TICKS_PER_HOUR
DISCHARGE_RPM = 64
MIN_DISCHARGE = 1.0
STRESS_CAPACITY = 32.0
STRESS_IMPACT = 64.0
SYNC_TICKS = 20
GOGGLE_BAR = 20

CLOCKWISE, COUNTER_CLOCKWISE = -1, 1
DEFAULT_DIRECTION = CLOCKWISE
DIRECTION_TITLE = "放能时旋转方向"
UNIT = "su时"

MODE_NUMBER, MODE_PERCENT, MODE_BAR = range(3)

FACE_NAMES = ("down", "up", "north", "south", "west", "east")
AXIS_OF = ("y", "y", "z", "z", "x", "x")
NORMALS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))


def placementFacing(preferred, looking, sneaking):
    if preferred is not None and not sneaking:
        return preferred
    return looking


def crudeLevel(charge, levels=LEVELS):
    if charge >= MAX_CHARGE:
        return levels
    if charge <= 0:
        return 0
    return int(charge / MAX_CHARGE * (levels - 1)) + 1


def stageComplete(discharging, level):
    return level == 0 if discharging else level == LEVELS


def generatedSpeed(discharging, complete, direction):
    if not discharging or complete:
        return 0.0
    return float(DISCHARGE_RPM) * (-1 if direction == CLOCKWISE else 1)


def stressCapacity(discharging, complete):
    return STRESS_CAPACITY if discharging and not complete else 0.0


def stressImpact(discharging, complete):
    return STRESS_IMPACT if not discharging and not complete else 0.0


def tickCharge(charge, discharging, speed, networkStress, networkCapacity, generated):
    if discharging:
        if charge > 0 and networkStress > 0:
            return max(charge - STRESS_CAPACITY * abs(generated), 0.0)
        if charge > 0:
            return max(charge - MIN_DISCHARGE, 0.0)
        return charge
    if charge < MAX_CHARGE and networkCapacity > 0:
        return min(charge + STRESS_IMPACT * abs(speed), MAX_CHARGE)
    return charge


def modifier(facing, complete, face):
    if AXIS_OF[face] != AXIS_OF[facing]:
        return 0.0
    if face != facing and not complete:
        return 0.0
    return 1.0


def swap(discharging, level, charge, heldItem, byPlayer):
    if discharging:
        if heldItem != CHARGED_BATTERY:
            return None
        if (byPlayer and level == LEVELS) or (not byPlayer and charge > CHARGE_THRESHOLD):
            return None
        return MAX_CHARGE, KINETIC_BATTERY
    if heldItem != KINETIC_BATTERY or level < LEVELS:
        return None
    return 0.0, CHARGED_BATTERY


def chargeHours(charge):
    return charge / TICKS_PER_HOUR


def formatHours(hours):
    return ("%.2f" % hours).rstrip("0").rstrip(".")


def statusText(discharging, complete, loaded):
    if discharging and not complete:
        return "放能中" if loaded else "放能中（节能模式）"
    if not discharging and not complete:
        return "充能中"
    return "空" if discharging else "已充满"


def chargeBar(charge):
    filled = crudeLevel(charge, GOGGLE_BAR)
    return "|" * filled + "." * (GOGGLE_BAR - filled)


def displayNumber(progress, flapDisplay):
    hours = int(progress * CAPACITY_SU_HOURS + 0.5)
    return "%d%s%s" % (hours, " " if flapDisplay else "", UNIT)


def valueBoxOffset(facing, side):
    return tuple(0.5 + s * 7.5 / 16 - f * 5 / 16.0 for s, f in zip(NORMALS[side], NORMALS[facing]))
