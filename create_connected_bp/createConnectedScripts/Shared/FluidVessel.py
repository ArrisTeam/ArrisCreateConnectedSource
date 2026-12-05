# -*- coding: utf-8 -*-

VESSEL = "create_connected:fluid_vessel"
CREATIVE_VESSEL = "create_connected:creative_fluid_vessel"
BLOCKS = (VESSEL, CREATIVE_VESSEL)
COMPONENT = "CreateConnectedFluidVesselComponent"

MAX_WIDTH = 3
MAX_LENGTH = 32
PER_BLOCK = 8000
AXES = ("x", "z")

CAP_SIZE = 1 / 4.0
HULL_SIZE = 1 / 16.0 + 1 / 128.0
END_GAP = 0.004

AXIS_STATE = "create_connected:axis"
WINDOW_STATE = "create_connected:window"
WIDTH_STATE = "create_connected:width"
DIRECTIONS = ("down", "up", "north", "south", "east", "west")
OFFSETS = {"down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0),
           "west": (-1, 0, 0)}
CONNECT_STATES = {name: "create_connected:" + name for name in DIRECTIONS}
FACES = ("down", "up", "north", "south", "west", "east")

TRANSFORMATION = {"x": [0, 0, 90], "z": [90, 0, 0]}
_SHOWN_AT = {
    "x": {"up": "west", "down": "east", "east": "up", "west": "down", "north": "north", "south": "south"},
    "z": {"up": "south", "down": "north", "north": "up", "south": "down", "east": "east", "west": "west"},
}


def maxLength(axis, width):
    return MAX_LENGTH


def capacity(width, length):
    return width * width * length * PER_BLOCK


def placementAxis(clickedAxis, sneaking, playerFacing):
    if not sneaking and clickedAxis in AXES:
        return clickedAxis
    return "z" if playerFacing in ("north", "south") else "x"


def layerPlacement(axis, controller, width, length, clickedFace, placedPos):
    if width == 1:
        return None
    faceAxis = "x" if clickedFace in ("east", "west") else "z" if clickedFace in ("north", "south") else None
    if faceAxis != axis:
        return None
    index = 0 if axis == "x" else 2
    start = list(controller)
    start[index] = controller[index] + length if clickedFace in ("east", "south") else controller[index] - 1
    if start[index] != placedPos[index]:
        return None
    out = []
    for first in range(width):
        for second in range(width):
            if axis == "x":
                out.append((start[0], start[1] + first, start[2] + second))
            else:
                out.append((start[0] + first, start[1] + second, start[2]))
    return out


def fluidBox(axis, width, length, level):
    totalHeight = width - 2 * HULL_SIZE
    if level < 1 / (512.0 * totalHeight):
        return None
    filled = min(max(level * totalHeight, 0.0), totalHeight)
    along = (CAP_SIZE + END_GAP, length - CAP_SIZE - END_GAP)
    across = (HULL_SIZE, width - HULL_SIZE)
    if axis == "x":
        return (along[0], HULL_SIZE, across[0]), (along[1], HULL_SIZE + filled, across[1])
    return (across[0], HULL_SIZE, along[0]), (across[1], HULL_SIZE + filled, along[1])


def liquidPlacement(axis, controller, width, length, level):
    box = fluidBox(axis, width, length, level)
    if box is None:
        return None
    low, high = box
    base = (controller[0] + (low[0] + high[0]) / 2.0, controller[1] + low[1], controller[2] + (low[2] + high[2]) / 2.0)
    return base, tuple(high[i] - low[i] for i in range(3))


def geometryMask(axis, connections):
    return "".join("1" if connections.get(_SHOWN_AT[axis][face]) else "0" for face in DIRECTIONS)


def worldConnections(axis, mask):
    return {_SHOWN_AT[axis][face]: bit == "1" for face, bit in zip(DIRECTIONS, mask)}


def offset(pos, direction):
    delta = OFFSETS[direction]
    return (pos[0] + delta[0], pos[1] + delta[1], pos[2] + delta[2])
