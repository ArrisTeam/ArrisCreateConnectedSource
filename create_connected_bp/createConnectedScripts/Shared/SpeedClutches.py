# -*- coding: utf-8 -*-

NAMESPACE = "create_connected"
CENTRIFUGAL = NAMESPACE + ":centrifugal_clutch"
FREEWHEEL = NAMESPACE + ":freewheel_clutch"
BLOCKS = (CENTRIFUGAL, FREEWHEEL)

COMPONENT = "CreateConnectedSpeedClutchComponent"
UNCOUPLED_STATE = NAMESPACE + ":uncoupled"

MAX_SPEED = 256
DEFAULT_THRESHOLD = 64
CLOCKWISE, COUNTER_CLOCKWISE = -1, 1
DEFAULT_DIRECTION = CLOCKWISE

THRESHOLD_TITLE = "速度阈值"
DIRECTION_TITLE = "旋转方向"

FACE_NAMES = ("down", "up", "north", "south", "west", "east")
AXIS_OF = ("y", "y", "z", "z", "x", "x")
AXIS_FACES = {"y": (0, 1), "z": (2, 3), "x": (4, 5)}
_RPM_INDEX = {1: 0, 0: 1, 5: 2, 4: 3, 3: 4, 2: 5}


def _sign(value):
    return (value > 0) - (value < 0)


def thresholdReached(speed, threshold):
    speed = abs(speed)
    if speed <= 0:
        return False
    if threshold < 0:
        return speed <= abs(threshold)
    return speed >= abs(threshold)


def correctDirection(speed, direction):
    return _sign(speed) == direction


def shouldCouple(blockName, speed, threshold, direction):
    if blockName == CENTRIFUGAL:
        return thresholdReached(speed, threshold)
    return correctDirection(speed, direction)


def nextCoupling(blockName, speed, overstressed, uncoupled, threshold, direction):
    coupled = shouldCouple(blockName, speed, threshold, direction)
    if coupled == (not uncoupled) or overstressed:
        return None
    return not coupled


def judge(blockName, lastSpeed, speed, overstressed, uncoupled, threshold, direction):
    if lastSpeed is not None and speed != lastSpeed and not (uncoupled and lastSpeed):
        overstressed = False
    return nextCoupling(blockName, speed, overstressed, uncoupled, threshold, direction)


def placementFacing(preferred, looking, sneaking):
    if preferred is not None and not sneaking:
        return preferred ^ 1
    return looking if sneaking else looking ^ 1


def modifier(facing, uncoupled, face):
    return 0.0 if uncoupled and face == facing else 1.0


def fedFromFacing(facing, pos, source):
    if source is None or not 0 <= facing <= 5:
        return False
    axis = "xyz".index(AXIS_OF[facing])
    offset = source[axis] - pos[axis]
    return offset > 0 if facing & 1 else offset < 0


def clampThreshold(value):
    magnitude = max(1, min(MAX_SPEED, abs(int(value))))
    return -magnitude if value < 0 else magnitude


def thresholdText(value):
    return str(abs(int(value)))


def thresholdReadout(value):
    return ("≤" if value < 0 else "≥") + str(max(1, abs(int(value))))


def directionText(value):
    return "⟳" if value < 0 else "⟲"


def directionReadout(value):
    return "顺时针" if value < 0 else "逆时针"


def clutchChannels(facing, rpms):
    negative, positive = AXIS_FACES[AXIS_OF[facing]]
    low, high = -rpms[_RPM_INDEX[negative]], -rpms[_RPM_INDEX[positive]]
    return (high, low, high, low, low, high)


def clutchPose(facing):
    return {"x": (2, 0, -90), "z": (0, -90, 0), "y": (1, 0, 0)}[AXIS_OF[facing]]


def phaseOffset(axis, pos):
    total = sum(value for name, value in zip("xyz", pos) if name != axis)
    return 22.5 if total % 2 == 0 else 0.0


def clutchPhase(facing, pos):
    return -phaseOffset(AXIS_OF[facing], pos)
