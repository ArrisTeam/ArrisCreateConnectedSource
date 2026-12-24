# -*- coding: utf-8 -*-

from ..CreateSDK.DiodeInterval import settingsToTicks, ticksToSettings
from . import InventoryPorts, KineticBattery, KineticBridge, OverstressClutch, SpeedClutches

VALUE, ROW = "Value", "Row"
SPEED, DIRECTION, TIMINGS, STRESS_IMPACT = "Speed", "RotationDirection", "Timings", "Stress Impact"
FILTERING = "Filtering"

KEYS = {
    SpeedClutches.CENTRIFUGAL: SPEED,
    SpeedClutches.FREEWHEEL: DIRECTION,
    KineticBattery.KINETIC_BATTERY: DIRECTION,
    OverstressClutch.OVERSTRESS_CLUTCH: TIMINGS,
    KineticBridge.BRIDGE: STRESS_IMPACT,
}
FILTER_KEYS = {InventoryPorts.BRIDGE: FILTERING}


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return 0


def _settings(key, value):
    value = int(value)
    if key == SPEED:
        return (0 if value < 0 else 1), abs(value)
    if key == DIRECTION:
        return 0, (0 if value == SpeedClutches.CLOCKWISE else 1)
    if key == TIMINGS:
        return ticksToSettings(value)
    return 0, abs(value)


def _fromSettings(key, row, value):
    if key == SPEED:
        value = max(1, value)
        return SpeedClutches.clampThreshold(-value if row == 0 else value)
    if key == DIRECTION:
        return SpeedClutches.CLOCKWISE if value <= 0 else SpeedClutches.COUNTER_CLOCKWISE
    if key == TIMINGS:
        return settingsToTicks(row, value, OverstressClutch.MIN_DELAY, OverstressClutch.MAX_DELAY)
    return max(0, min(KineticBridge.MAX_SETTING, value))


def write(blockName, value):
    key = KEYS[blockName]
    row, column = _settings(key, value)
    return {key: {VALUE: column, ROW: row}}


def read(blockName, current, values):
    key = KEYS[blockName]
    data = values.get(key)
    if not isinstance(data, dict) or VALUE not in data or ROW not in data:
        return False, current, False
    row, column = _int(data[ROW]), _int(data[VALUE])
    return True, _fromSettings(key, row, column), (row, column) != _settings(key, current)
