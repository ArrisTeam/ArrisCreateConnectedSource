# -*- coding: utf-8 -*-
import math
from collections import OrderedDict

BLOCK = "create_connected:copycat_block"
SLAB = "create_connected:copycat_slab"
BEAM = "create_connected:copycat_beam"
VERTICAL_STEP = "create_connected:copycat_vertical_step"
STAIRS = "create_connected:copycat_stairs"
FENCE = "create_connected:copycat_fence"
WALL = "create_connected:copycat_wall"
FENCE_GATE = "create_connected:copycat_fence_gate"
BOARD = "create_connected:copycat_board"

CARDINAL_STATE = "minecraft:cardinal_direction"
VERTICAL_HALF_STATE = "minecraft:vertical_half"
TRAIT_STATES = (CARDINAL_STATE, VERTICAL_HALF_STATE)
AXIS_STATE = "create_connected:axis"
SLAB_TYPE_STATE = "create_connected:slab_type"
FACING_STATE = "create_connected:facing"
SHAPE_STATE = "create_connected:shape"
OPEN_STATE = "create_connected:open"
IN_WALL_STATE = "create_connected:in_wall"
POWERED_STATE = "create_connected:powered"
UP_STATE = "create_connected:up"
DOWN_STATE = "create_connected:down"
WALL_POST_STATE = "create:wall_post"
WALL_SIDE_STATES = OrderedDict((side, "create:wall_" + side) for side in ("north", "south", "east", "west"))
SIDE_STATES = OrderedDict([("north", "create_connected:north"), ("south", "create_connected:south"),
                           ("east", "create_connected:east"), ("west", "create_connected:west")])
FACE_STATES = OrderedDict([("down", DOWN_STATE), ("up", UP_STATE), ("north", SIDE_STATES["north"]),
                           ("south", SIDE_STATES["south"]), ("west", SIDE_STATES["west"]), ("east", SIDE_STATES["east"])])

AXES = ("x", "y", "z")
SLAB_TYPES = ("bottom", "top", "double")
HORIZONTALS = ("north", "south", "west", "east")
HALVES = ("bottom", "top")
STAIR_SHAPES = ("straight", "inner_left", "inner_right", "outer_left", "outer_right")
_STAIR_LR = {"inner_left": "inner_right", "inner_right": "inner_left", "outer_left": "outer_right",
             "outer_right": "outer_left", "straight": "straight"}
WALL_SIDES = ("none", "low", "tall")
BOOLEANS = (False, True)

SHAPES = OrderedDict([
    (BLOCK, OrderedDict()),
    (SLAB, OrderedDict([(AXIS_STATE, ("y", "x", "z")), (SLAB_TYPE_STATE, SLAB_TYPES)])),
    (BEAM, OrderedDict([(AXIS_STATE, ("y", "x", "z"))])),
    (VERTICAL_STEP, OrderedDict([(FACING_STATE, HORIZONTALS)])),
    (STAIRS, OrderedDict([(CARDINAL_STATE, HORIZONTALS), (VERTICAL_HALF_STATE, HALVES), (SHAPE_STATE, STAIR_SHAPES)])),
    (FENCE, OrderedDict((state, BOOLEANS) for state in SIDE_STATES.values())),
    (WALL, OrderedDict([(state, WALL_SIDES) for state in WALL_SIDE_STATES.values()] + [(WALL_POST_STATE, (True, False))])),
    (FENCE_GATE, OrderedDict([(CARDINAL_STATE, ("south", "north", "west", "east")), (OPEN_STATE, BOOLEANS),
                              (IN_WALL_STATE, BOOLEANS), (POWERED_STATE, BOOLEANS)])),
    (BOARD, OrderedDict((state, BOOLEANS) for state in FACE_STATES.values())),
])


ASSISTED = (SLAB, BEAM, VERTICAL_STEP)

TRAITS = {
    STAIRS: OrderedDict([("minecraft:placement_direction", {"enabled_states": [CARDINAL_STATE]}),
                         ("minecraft:placement_position", {"enabled_states": [VERTICAL_HALF_STATE]})]),
    FENCE_GATE: OrderedDict([("minecraft:placement_direction", {"enabled_states": [CARDINAL_STATE]})]),
}
TAGS = {STAIRS: "common:stairs", WALL: "common:walls", FENCE_GATE: "common:fence_gates"}


def jeStairShape(states):
    shape = states.get(SHAPE_STATE, "straight")
    return _STAIR_LR[shape] if states.get(VERTICAL_HALF_STATE, "bottom") == "bottom" else shape


def permutations(shape):
    combos = [OrderedDict()]
    for name, values in SHAPES[shape].items():
        combos = [OrderedDict(list(combo.items()) + [(name, value)]) for combo in combos for value in values]
    return combos


def appearanceStates(shape):
    return [(name, list(values)) for name, values in SHAPES[shape].items()]


CONNECTION_STATES = {FENCE: tuple(SIDE_STATES.values()), WALL: tuple(WALL_SIDE_STATES.values()), STAIRS: (SHAPE_STATE,),
                     FENCE_GATE: (IN_WALL_STATE,)}


def isUnconnected(shape, states):
    return shape in CONNECTION_STATES and all(states.get(name) == SHAPES[shape][name][0] for name in CONNECTION_STATES[shape])


def boardFaces(states):
    return [face for face, state in FACE_STATES.items() if states.get(state)]


def itemCount(shape, states):
    if shape == SLAB:
        return 2 if states.get(SLAB_TYPE_STATE) == "double" else 1
    if shape == BOARD:
        return max(1, len(boardFaces(states)))
    return 1


def shapeOf(blockName):
    return blockName if blockName in SHAPES else None


FACES = ("down", "up", "north", "south", "west", "east")
NORMALS = {"down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0),
           "east": (1, 0, 0)}
OPPOSITE = {"down": "up", "up": "down", "north": "south", "south": "north", "west": "east", "east": "west"}
AXIS_OF = {"down": "y", "up": "y", "north": "z", "south": "z", "west": "x", "east": "x"}
_AXIS_INDEX = {"x": 0, "y": 1, "z": 2}
_POSITIVE = {"x": "east", "y": "up", "z": "south"}
_NEGATIVE = {"x": "west", "y": "down", "z": "north"}
CLOCKWISE = {"north": "east", "east": "south", "south": "west", "west": "north"}
COUNTER_CLOCKWISE = {value: key for key, value in CLOCKWISE.items()}
_REACH = 2 / 16.0
_ON_BORDER = 1e-3
_BOARD_DEPTH = 1 / 16.0


def faceName(face):
    if face in FACES:
        return face
    try:
        return FACES[int(face)]
    except (TypeError, ValueError, IndexError):
        return None


def localHit(face, click):
    normal = NORMALS[face]
    return tuple(float(click[i]) - normal[i] for i in range(3))


def slabPlacement(face, hit, lookAxis):
    flag = hit[_AXIS_INDEX[lookAxis]] > 0.5
    bottom = face == _POSITIVE[lookAxis] or (AXIS_OF[face] != lookAxis and not flag)
    return {AXIS_STATE: lookAxis, SLAB_TYPE_STATE: "bottom" if bottom else "top"}


def slabMerges(states, face, hit):
    slabType, axis = states.get(SLAB_TYPE_STATE), states.get(AXIS_STATE)
    if slabType not in ("bottom", "top") or axis not in AXES:
        return False
    flag = hit[_AXIS_INDEX[axis]] > 0.5
    if slabType == "bottom":
        return face == _POSITIVE[axis] or flag
    return face == _NEGATIVE[axis] or not flag


def _stepMaps():
    vertical, horizontal = {}, {}
    for main in ("south", "west", "north", "east"):
        cross = COUNTER_CLOCKWISE[main]
        mainOffset = 1 if main in ("east", "south") else -1
        crossOffset = 1 if cross in ("east", "south") else -1
        if AXIS_OF[main] == "x":
            vertical[(mainOffset, crossOffset)] = main
        else:
            vertical[(crossOffset, mainOffset)] = main
        horizontal[(OPPOSITE[main], crossOffset)] = main
        horizontal[(OPPOSITE[cross], mainOffset)] = main
    return vertical, horizontal


_STEP_VERTICAL, _STEP_HORIZONTAL = _stepMaps()


def verticalStepFacing(face, hit):
    xOffset = 1 if hit[0] > 0.5 else -1
    zOffset = 1 if hit[2] > 0.5 else -1
    if AXIS_OF[face] == "y":
        return _STEP_VERTICAL[(xOffset, zOffset)]
    return _STEP_HORIZONTAL[(face, zOffset if AXIS_OF[face] == "x" else xOffset)]


def facedPlacement(shape, face, hit, heading):
    states = {CARDINAL_STATE: heading}
    if shape == STAIRS:
        states[VERTICAL_HALF_STATE] = "top" if face == "down" or (face != "up" and hit[1] > 0.5) else "bottom"
    return states


def boardAddedFace(states, face, hit):
    opposite = OPPOSITE[face]
    replace = False
    if not states.get(FACE_STATES[opposite]):
        boundary = 1.0 if opposite in ("up", "south", "east") else 0.0
        replace = abs(boundary - hit[_AXIS_INDEX[AXIS_OF[opposite]]]) < _REACH
    if not replace and not states.get(FACE_STATES[face]):
        local = hit[_AXIS_INDEX[AXIS_OF[face]]]
        offset = local - math.floor(local + 0.5)
        replace = _ON_BORDER < (offset if face in ("up", "south", "east") else -offset) < _REACH
    if not replace:
        return None
    return opposite if not states.get(FACE_STATES[opposite]) else face


def boardRemovedFace(states, face, hit):
    present = boardFaces(states)
    if len(present) <= 1:
        return None

    def gap(candidate):
        return abs((1.0 if candidate in ("up", "south", "east") else 0.0) - hit[_AXIS_INDEX[AXIS_OF[candidate]]])

    options = [candidate for candidate in present if gap(candidate) < _REACH] or [min(present, key=gap)]
    return ([candidate for candidate in options if AXIS_OF[candidate] == AXIS_OF[face]] or options)[0]


def stackTarget(clickedName, clickedStates, targetName, targetStates, itemName, face, click, sneaking):
    if itemName == SLAB and clickedName == SLAB and not sneaking:
        return None
    for adjacent, name, states, hit in ((False, clickedName, clickedStates, tuple(click)),
                                        (True, targetName, targetStates, localHit(face, click))):
        if name != itemName:
            continue
        if itemName == SLAB and slabMerges(states, face, hit):
            out = dict(states)
            out[SLAB_TYPE_STATE] = "double"
            return adjacent, out
        if itemName == BOARD:
            added = boardAddedFace(states, face, hit)
            if added is not None:
                out = dict(states)
                out[FACE_STATES[added]] = True
                return adjacent, out
    return None


def _slice(face, depth):
    box = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0]
    axis = _AXIS_INDEX[AXIS_OF[face]]
    if face == _POSITIVE[AXIS_OF[face]]:
        box[axis] = 1.0 - depth
    else:
        box[axis + 3] = depth
    return tuple(box)


def stackedBoxes(before, after):
    boxes = []
    axis = before.get(AXIS_STATE)
    if axis in AXES and before.get(SLAB_TYPE_STATE) != after.get(SLAB_TYPE_STATE):
        boxes.append(_slice((_POSITIVE if before.get(SLAB_TYPE_STATE) == "bottom" else _NEGATIVE)[axis], 0.5))
    boxes.extend(_slice(face, _BOARD_DEPTH) for face, state in FACE_STATES.items()
                 if after.get(state) and not before.get(state))
    return boxes


_OCTANTS = [(x, y, z) for y in (0, 1) for z in (0, 1) for x in (0, 1)]


def boardBoxes(states):
    return [_slice(face, _BOARD_DEPTH) for face in boardFaces(states) or ("down",)]


def _post(half, height):
    return (0.5 - half, 0.0, 0.5 - half, 0.5 + half, height, 0.5 + half)


def _arm(side, half, height):
    box = list(_post(half, height))
    axis = _AXIS_INDEX[AXIS_OF[side]]
    if side == _POSITIVE[AXIS_OF[side]]:
        box[axis + 3] = 1.0
    else:
        box[axis] = 0.0
    return tuple(box)


def fenceBoxes(states, height=1.0):
    return [_post(2 / 16.0, height)] + [_arm(side, 2 / 16.0, height) for side in HORIZONTALS if states.get(SIDE_STATES[side])]


def wallBoxes(states, low=14 / 16.0, tall=1.0):
    heights = {"low": low, "tall": tall}
    boxes = [_post(4 / 16.0, tall)] if states.get(WALL_POST_STATE) else []
    boxes.extend(_arm(side, 3 / 16.0, heights[states[WALL_SIDE_STATES[side]]]) for side in HORIZONTALS
                 if states.get(WALL_SIDE_STATES[side]) in heights)
    return boxes


def _onSide(octant, side):
    axis = AXIS_OF[side]
    return octant[_AXIS_INDEX[axis]] == int(side == _POSITIVE[axis])


def _inStairs(octant, facing, half, shape):
    if _onSide(octant, "up" if half == "top" else "down"):
        return True
    front = _onSide(octant, facing)
    if shape == "straight":
        return front
    corner = _onSide(octant, (COUNTER_CLOCKWISE if shape.endswith("left") else CLOCKWISE)[facing])
    return (front or corner) if shape.startswith("inner") else (front and corner)


def stairBoxes(states):
    facing, half, shape = states[CARDINAL_STATE], states[VERTICAL_HALF_STATE], jeStairShape(states)
    left = set(octant for octant in _OCTANTS if _inStairs(octant, facing, half, shape))
    boxes = []
    for start in _OCTANTS:
        if start not in left:
            continue
        cells = [start]
        for axis in (0, 2, 1):
            grown = [tuple(value + (index == axis) for index, value in enumerate(cell)) for cell in cells]
            if left.issuperset(grown):
                cells += grown
        left.difference_update(cells)
        boxes.append(tuple(value / 2.0 for value in cells[0]) + tuple((value + 1) / 2.0 for value in cells[-1]))
    return boxes


OUTLINES = OrderedDict([(STAIRS, stairBoxes), (FENCE, fenceBoxes), (WALL, wallBoxes), (BOARD, boardBoxes)])


def pickBoxes(view):
    states = view.states()
    return OUTLINES[view.name](states) if all(name in states for name in SHAPES[view.name]) else None


def leavesCell(origin, direction):
    distance, axis = min(((float(direction[index] > 0) - origin[index]) / direction[index], index)
                         for index in range(3) if direction[index])
    return distance, (_POSITIVE if direction[axis] > 0 else _NEGATIVE)["xyz"[axis]]


_RAY_END = 0.5 - 1 / 64.0


def deployerHeading(facing):
    return facing if facing in CLOCKWISE else "east"


def deployerPlacement(shape, facing):
    face = OPPOSITE[facing]
    hit = tuple(0.5 + NORMALS[facing][index] * _RAY_END for index in range(3))
    if shape == SLAB:
        return slabPlacement(face, hit, AXIS_OF[facing])
    if shape == BEAM:
        return {AXIS_STATE: AXIS_OF[facing]}
    if shape == VERTICAL_STEP:
        return {FACING_STATE: verticalStepFacing(face, hit)}
    if shape == BOARD:
        return {state: name == facing for name, state in FACE_STATES.items()}
    return facedPlacement(shape, face, hit, deployerHeading(facing)) if shape in TRAITS else {}


def gateInLine(states, side):
    facing = states.get(CARDINAL_STATE)
    if facing is None:
        facing = {0: "south", 1: "west", 2: "north", 3: "east"}.get(int(states.get("direction", 0) or 0))
    return facing in AXIS_OF and AXIS_OF[facing] == AXIS_OF[CLOCKWISE[side]]


def gateToggled(states, playerFacing):
    out = dict(states)
    if states.get(OPEN_STATE):
        out[OPEN_STATE] = False
        return out
    if states.get(CARDINAL_STATE) == OPPOSITE.get(playerFacing):
        out[CARDINAL_STATE] = playerFacing
    out[OPEN_STATE] = True
    return out


def gateSides(facing):
    return ("west", "east") if AXIS_OF[facing] == "z" else ("north", "south")


_SLAB_DIRECTION = {("x", "bottom"): "west", ("x", "top"): "east", ("y", "bottom"): "down", ("y", "top"): "up",
                   ("z", "bottom"): "north", ("z", "top"): "south"}
_HALF_TURN = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "up", "down": "down"}
_STAIR_SWAP = {"inner_left": "inner_right", "inner_right": "inner_left", "outer_left": "outer_right",
               "outer_right": "outer_left", "straight": "straight"}


def transformStates(shape, states, transform):
    out = dict(states)
    if shape in (SLAB, BEAM):
        axis = states.get(AXIS_STATE)
        if axis not in AXES:
            return out
        if shape == SLAB and transform.axis == "y" and states.get(SLAB_TYPE_STATE) in ("bottom", "top"):
            turned = transform.apply(_SLAB_DIRECTION[(axis, states[SLAB_TYPE_STATE])])
            out[AXIS_STATE] = AXIS_OF[turned]
            out[SLAB_TYPE_STATE] = "top" if turned in ("up", "south", "east") else "bottom"
        else:
            out[AXIS_STATE] = AXIS_OF[transform.apply(_POSITIVE[axis])]
        return out
    if shape == STAIRS:
        return _transformStairs(out, states, transform)
    if transform.axis != "y":
        if transform.turns % 4 != 2:
            return out
        return _halfTurn(shape, out, states, transform.axis)
    if shape == VERTICAL_STEP:
        return _transformVerticalStep(out, states, transform)
    if shape == FENCE_GATE and states.get(CARDINAL_STATE) in CLOCKWISE:
        out[CARDINAL_STATE] = transform.apply(states[CARDINAL_STATE])
    elif shape == FENCE:
        for side, state in SIDE_STATES.items():
            out[SIDE_STATES[transform.apply(side)]] = states.get(state, False)
    elif shape == WALL:
        for side, state in WALL_SIDE_STATES.items():
            out[WALL_SIDE_STATES[transform.apply(side)]] = states.get(state, "none")
    elif shape == BOARD:
        for face, state in FACE_STATES.items():
            out[FACE_STATES[transform.apply(face)]] = states.get(state, False)
    return out


def _halfTurn(shape, out, states, rotationAxis):
    if shape in (VERTICAL_STEP, FENCE_GATE):
        state = FACING_STATE if shape == VERTICAL_STEP else CARDINAL_STATE
        facing = states.get(state)
        if facing in CLOCKWISE and AXIS_OF[facing] != rotationAxis:
            out[state] = _HALF_TURN[facing]
        return out
    table = {FENCE: SIDE_STATES, WALL: WALL_SIDE_STATES, BOARD: FACE_STATES}.get(shape)
    if table:
        for direction, state in table.items():
            if state in states:
                out[table[_HALF_TURN[direction]]] = states[state]
    return out


def _transformVerticalStep(out, states, transform):
    facing = states.get(FACING_STATE)
    if facing not in CLOCKWISE:
        return out
    if transform.mirror != "none":
        flipped = "z" if transform.mirror == "left_right" else "x"
        facing = COUNTER_CLOCKWISE[facing] if AXIS_OF[facing] == flipped else CLOCKWISE[facing]
    for _turn in range(transform.turns % 4):
        facing = CLOCKWISE[facing]
    out[FACING_STATE] = facing
    return out


def _transformStairs(out, states, transform):
    facing, half = states.get(CARDINAL_STATE), states.get(VERTICAL_HALF_STATE, "bottom")
    if facing not in CLOCKWISE:
        return out
    if transform.axis == "y":
        shape = jeStairShape(states)
        if transform.mirror == "left_right" and AXIS_OF[facing] == "z":
            facing, shape = _HALF_TURN[facing], _STAIR_SWAP[shape]
        elif transform.mirror == "front_back" and AXIS_OF[facing] == "x":
            facing = _HALF_TURN[facing]
            shape = shape if shape.startswith("inner") else _STAIR_SWAP[shape]
        for _turn in range(transform.turns % 4):
            facing = CLOCKWISE[facing]
        out[CARDINAL_STATE] = facing
        out[SHAPE_STATE] = _STAIR_LR[shape] if half == "bottom" else shape
        return out
    if AXIS_OF[facing] != transform.axis:
        for _turn in range(transform.turns % 4):
            positive = facing in ("south", "east")
            if positive ^ (half == "bottom") ^ (AXIS_OF[facing] == "z"):
                half = "top" if half == "bottom" else "bottom"
            else:
                facing = _HALF_TURN[facing]
    elif transform.turns % 4 == 2:
        half = "top" if half == "bottom" else "bottom"
    if half != states.get(VERTICAL_HALF_STATE, "bottom"):
        out[SHAPE_STATE] = _STAIR_LR[jeStairShape(states)] if half == "bottom" else jeStairShape(states)
    out[CARDINAL_STATE] = facing
    out[VERTICAL_HALF_STATE] = half
    return out


def registerOpenableGate(ctx):
    if ctx.hasCapability("openable_blocks"):
        ctx.ext.registerOpenableBlock(FENCE_GATE, "fence_gate", {"open": OPEN_STATE, "facing": CARDINAL_STATE})


def registerPickBoxes(ctx, side):
    if ctx.hasCapability("pick_boxes"):
        from ..CreateSDK import PickBoxes
        getattr(PickBoxes, side).register(OUTLINES, pickBoxes)


def registerCopycatMaterials(ctx):
    from ..CreateSDK.Copycats import limitNamespaceMaterials
    from .FanCatalysts import ALL_CATALYSTS
    limitNamespaceMaterials("create_connected", ALL_CATALYSTS)
