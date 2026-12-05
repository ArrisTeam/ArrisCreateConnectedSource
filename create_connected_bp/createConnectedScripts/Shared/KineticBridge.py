# -*- coding: utf-8 -*-

BRIDGE = "create_connected:kinetic_bridge"
DESTINATION = "create_connected:kinetic_bridge_destination"
COMPONENT = "CreateConnectedKineticBridgeComponent"
DESTINATION_COMPONENT = "CreateConnectedKineticBridgeDestinationComponent"

DEFAULT_SETTING = 40
MAX_SETTING = 160
TITLE = u"每 RPM 应力影响"
ROW_LABEL = u"应力影响"
NOT_ENOUGH_SPACE = "清理阻挡的方块以便放置"

FACE_NAMES = ("down", "up", "north", "south", "west", "east")
OFFSETS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))


def opposite(facing):
    return facing ^ 1


def stressMultiplier(setting):
    value = abs(int(setting))
    result = 2 ** (value / 10.0)
    return float(result) if value < 40 else float(int(result))


def formatMultiplier(setting):
    value = stressMultiplier(setting)
    if value == int(value):
        text = "{:,}".format(int(value))
    else:
        text = ("%.2f" % value).rstrip("0").rstrip(".")
    return text + "x"


def generatedSpeed(bridgeSpeed, facing):
    return float(bridgeSpeed) if facing in (1, 3, 5) else -float(bridgeSpeed)


def placementFacing(preferred, look, sneaking):
    if preferred is None or sneaking:
        return opposite(look) if sneaking else look
    return opposite(preferred)


def neighbor(pos, facing):
    dx, dy, dz = OFFSETS[facing]
    return (pos[0] + dx, pos[1] + dy, pos[2] + dz)


def destinationOf(bridgePos, facing):
    return neighbor(bridgePos, facing)


def sourceOf(destinationPos, facing):
    return neighbor(destinationPos, opposite(facing))


def facingFromAux(aux):
    facing = int(aux) & 7
    return facing if facing < 6 else None


def valueBoxSide(facing, side):
    return facing is not None and side // 2 != facing // 2
