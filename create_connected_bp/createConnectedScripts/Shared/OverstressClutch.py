# -*- coding: utf-8 -*-

OVERSTRESS_CLUTCH = "create_connected:overstress_clutch"
POWERED_STATE = "create_connected:powered"
COMPONENT = "CreateConnectedOverstressClutchComponent"

COUPLED = "coupled"
UNCOUPLING = "uncoupling"
UNCOUPLED = "uncoupled"

COUPLE = "couple"
UNCOUPLE = "uncouple"

MIN_DELAY = 1
MAX_DELAY = 60 * 20 * 60

DELAY_TITLE = "解耦延迟"
UNCOUPLED_LABEL = "未耦合"
UNCOUPLED_EXPLANATION = ("该离合器因应力过载断开。", "请修复网络，然后用扳手或红石脉冲信号重置该离合器。")

_AXES = ("z", "y", "x")


def tick(state, powered, overstressed, delay, maxDelay):
    if state == UNCOUPLED:
        if powered and not overstressed:
            return COUPLED, 0, COUPLE
        return state, delay, None
    if state == COUPLED:
        if overstressed and not powered:
            return UNCOUPLING, max(0, maxDelay - 1), None
        return state, 0, None
    if powered or not overstressed:
        return COUPLED, 0, None
    if delay <= 0:
        return UNCOUPLED, 0, UNCOUPLE
    return state, delay - 1, None


def canReset(state, overstressed):
    return state == UNCOUPLED and not overstressed


def clampDelay(value):
    return max(MIN_DELAY, min(MAX_DELAY, int(value)))


def valueBoxOnSide(facing, side):
    if facing not in (1, 3, 5):
        return True
    return side // 2 != facing // 2


def axisFromAux(aux):
    return _AXES[(int(aux) // 4) % 3]
