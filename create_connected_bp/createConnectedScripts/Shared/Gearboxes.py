# -*- coding: utf-8 -*-

NAMESPACE = "create_connected"

PARALLEL = NAMESPACE + ":parallel_gearbox"
VERTICAL_PARALLEL = NAMESPACE + ":vertical_parallel_gearbox"
SIX_WAY = NAMESPACE + ":six_way_gearbox"
VERTICAL_SIX_WAY = NAMESPACE + ":vertical_six_way_gearbox"
BRASS = NAMESPACE + ":brass_gearbox"
VERTICAL_BRASS = NAMESPACE + ":vertical_brass_gearbox"

KIND_PARALLEL = "parallel"
KIND_SIX_WAY = "six_way"
KIND_BRASS = "brass"

BLOCKS = {
    PARALLEL: (KIND_PARALLEL, False),
    VERTICAL_PARALLEL: (KIND_PARALLEL, True),
    SIX_WAY: (KIND_SIX_WAY, False),
    VERTICAL_SIX_WAY: (KIND_SIX_WAY, True),
    BRASS: (KIND_BRASS, False),
    VERTICAL_BRASS: (KIND_BRASS, True),
}
PAIRS = {
    KIND_PARALLEL: (PARALLEL, VERTICAL_PARALLEL),
    KIND_SIX_WAY: (SIX_WAY, VERTICAL_SIX_WAY),
    KIND_BRASS: (BRASS, VERTICAL_BRASS),
}

COMPONENT = "CreateConnectedGearboxComponent"

FLIP_STATES = tuple("%s:face_%d_flipped" % (NAMESPACE, index) for index in range(1, 5))
DEFAULT_FLIPS = (True, True, False, False)

DOWN, UP, NORTH, SOUTH, WEST, EAST = range(6)
AXIS_OF = ("y", "y", "z", "z", "x", "x")
OTHER_HORIZONTAL = {"x": "z", "z": "x"}


def isPositive(face):
    return face in (UP, SOUTH, EAST)


def jeAxis(blockName, createAxis):
    if not BLOCKS[blockName][1]:
        return "y"
    return OTHER_HORIZONTAL.get(createAxis, "x")


def placementFor(kind, axis):
    flat, vertical = PAIRS[kind]
    if axis == "y":
        return flat, None
    return vertical, OTHER_HORIZONTAL[axis]


def faceId(face, axis):
    if AXIS_OF[face] == axis:
        return 0
    return [direction for direction in range(6) if AXIS_OF[direction] != axis].index(face) + 1


def flipsFromStates(states):
    return tuple(bool(states.get(name, default)) for name, default in zip(FLIP_STATES, DEFAULT_FLIPS))


def flipsToMask(flips):
    return sum(1 << index for index, flipped in enumerate(flips) if flipped)


def flipsFromMask(mask):
    return tuple(bool(mask & (1 << index)) for index in range(4))


def toggledFlips(face, axis, flips):
    index = faceId(face, axis)
    if index == 0:
        return None
    out = list(flips)
    out[index - 1] = not out[index - 1]
    return tuple(out)


def parallelModifier(face, source):
    return 1.0 if isPositive(face) == isPositive(source) else -1.0


def sixWayModifier(axis, face, source):
    modifier = parallelModifier(face, source)
    faceOnAxis, sourceOnAxis = AXIS_OF[face] == axis, AXIS_OF[source] == axis
    if faceOnAxis != sourceOnAxis:
        modifier *= -0.5 if faceOnAxis else -2.0
    return modifier


def brassModifier(axis, flips, face, source):
    modifier = parallelModifier(face, source)
    for index in (faceId(face, axis), faceId(source, axis)):
        if 1 <= index <= 4 and flips[index - 1]:
            modifier = -modifier
    return modifier


def modifier(blockName, axis, flips, face, source):
    if source is None:
        return 1.0
    kind = BLOCKS[blockName][0]
    if kind == KIND_SIX_WAY:
        return sixWayModifier(axis, face, source)
    if kind == KIND_BRASS:
        return brassModifier(axis, flips, face, source)
    return parallelModifier(face, source)


def phaseOffset(axis, pos):
    total = sum(value for name, value in zip("xyz", pos) if name != axis)
    return 22.5 if total % 2 == 0 else 0.0


def phases(pos):
    return (-phaseOffset("x", pos), phaseOffset("y", pos), phaseOffset("z", pos))


def worldAlignedChannels(rpms):
    up, down, east, west, south, north = rpms
    return (-up, -down, -west, -east, south, north)


def verticalChannels(createAxis, rpms):
    up, down, east, west, south, north = rpms
    if createAxis == "x":
        return (-up, -down, 0.0, 0.0, east, west)
    return (-up, -down, 0.0, 0.0, south, north)


AXIS_STATE = "create:axis"
_POSITIVE_FACE = {"x": EAST, "y": UP, "z": SOUTH}
_MIRROR_AXIS = {"left_right": "z", "front_back": "x"}


def transformedFlips(axis, newAxis, flips, turn, mirrorAxis=None):
    out = [False] * 4
    for face in range(6):
        index = faceId(face, axis)
        if index == 0:
            continue
        newIndex = faceId(turn(face), newAxis)
        if newIndex:
            out[newIndex - 1] = flips[index - 1] != (axis == mirrorAxis)
    return tuple(out)


def transformStates(blockName, states, transform):
    vertical = BLOCKS[blockName][1]
    out = dict(states)
    axis = jeAxis(blockName, states.get(AXIS_STATE))
    newAxis = AXIS_OF[transform.apply(_POSITIVE_FACE[axis])]
    if (newAxis != "y") != vertical:
        return out
    if vertical:
        out[AXIS_STATE] = OTHER_HORIZONTAL[newAxis]
    if transform.axis == "y" and BLOCKS[blockName][0] == KIND_BRASS:
        flips = transformedFlips(axis, newAxis, flipsFromStates(states), transform.apply, _MIRROR_AXIS.get(transform.mirror))
        out.update(zip(FLIP_STATES, flips))
    return out
