# -*- coding: utf-8 -*-

from ..Shared import Copycats

COMPACT = ()


def valid(name, states):
    shape = Copycats.shapeOf(name)
    if shape is None:
        return False
    values = states or {}
    return all(values.get(state) in choices for state, choices in Copycats.SHAPES[shape].items())


def geometry(blockName, states):
    shape = Copycats.shapeOf(blockName)
    if shape is None:
        return None
    picks = []
    for state, choices in Copycats.SHAPES[shape].items():
        value = (states or {}).get(state, choices[0])
        value = {"true": True, "false": False}.get(value, value)
        if value not in choices:
            return None
        picks.append((state, choices.index(value), len(choices)))
    if shape == Copycats.FENCE_GATE:
        index = _gateIndex({state: position for state, position, _count in picks})
    else:
        index = 0
        for _state, position, count in picks:
            index = index * count + position
        if shape == Copycats.BOARD and index >= 32:
            index -= 1 if index > 32 else 32
    return "geometry.tgcc.%s_%d" % (shape.split(":", 1)[1], index)


def _gateIndex(positions):
    facing = positions[Copycats.CARDINAL_STATE]
    index = facing // 2 * 6 + positions[Copycats.IN_WALL_STATE]
    return index + 2 + 2 * (facing % 2) if positions[Copycats.OPEN_STATE] else index
