# -*- coding: utf-8 -*-

CRANK_WHEEL = "create_connected:crank_wheel"
LARGE_CRANK_WHEEL = "create_connected:large_crank_wheel"
COG_SIZES = {CRANK_WHEEL: 1, LARGE_CRANK_WHEEL: 2}
WHEELS = frozenset(COG_SIZES)

FACE_NAMES = ("down", "up", "north", "south", "west", "east")
AXES = ("y", "y", "z", "z", "x", "x")
OFFSETS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))


def neighbor(pos, side):
    dx, dy, dz = OFFSETS[side]
    return (pos[0] + dx, pos[1] + dy, pos[2] + dz)


def backSide(facing):
    return facing ^ 1


def _directionOf(axis, positive):
    return {"y": 0, "z": 2, "x": 4}[axis] + (1 if positive else 0)


def preferredFacing(neighborAxes):
    preferred = preferredAxis = None
    for side, axis in enumerate(neighborAxes):
        if axis is None or axis == AXES[side]:
            continue
        if preferredAxis is not None and preferredAxis != axis:
            return None
        preferred, preferredAxis = _directionOf(axis, side % 2 == 1), axis
    return preferred


def placementFacing(preferred, clickedFace, look, sneaking):
    if preferred is None or sneaking:
        return clickedFace
    return _directionOf(AXES[preferred], backSide(look) % 2 == 1)
