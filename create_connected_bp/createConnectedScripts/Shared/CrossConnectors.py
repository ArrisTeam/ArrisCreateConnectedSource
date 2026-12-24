# -*- coding: utf-8 -*-

NAMESPACE = "create_connected"
CROSS_CONNECTOR = NAMESPACE + ":cross_connector"
ANDESITE_ENCASED = NAMESPACE + ":andesite_encased_cross_connector"
BRASS_ENCASED = NAMESPACE + ":brass_encased_cross_connector"
BLOCKS = (CROSS_CONNECTOR, ANDESITE_ENCASED, BRASS_ENCASED)
ENCASED = (ANDESITE_ENCASED, BRASS_ENCASED)
AXIS_STATE = "create:axis"
AXES = ("x", "y", "z")

AXIS_OF = ("y", "y", "z", "z", "x", "x")
OPPOSITE = (1, 0, 3, 2, 5, 4)


def passes(axis, direction):
    return AXIS_OF[direction] != axis


def pickBoxes(axis):
    return [tuple(0.0 if side == along else 0.25 for side in AXES) + tuple(1.0 if side == along else 0.75 for side in AXES)
            for along in AXES if along != axis]


def preferredAxis(shaftSides):
    axis = None
    for side in shaftSides:
        sideAxis = AXIS_OF[side]
        if axis is not None and axis != sideAxis:
            return None
        axis = sideAxis
    return axis


def placementAxis(preferred, looking, clickedFace, sneaking):
    lookingAxis = AXIS_OF[looking]
    if preferred is not None and not sneaking:
        if lookingAxis == preferred:
            return "x" if preferred == "y" else "y"
        return lookingAxis
    if preferred is not None:
        return AXIS_OF[clickedFace]
    return lookingAxis
