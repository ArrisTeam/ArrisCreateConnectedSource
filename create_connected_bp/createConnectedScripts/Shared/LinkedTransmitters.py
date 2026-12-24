# -*- coding: utf-8 -*-

import math

ITEM = "create_connected:linked_transmitter"
COMPONENT = "CreateConnectedLinkedTransmitterComponent"
LEVER = "create_connected:linked_lever"
VANILLA_LEVER = "minecraft:lever"
ANALOG_LEVER = "create_connected:linked_analog_lever"
MAIN_ANALOG_LEVER = "create:analog_lever"

FACE_STATE = "create:face"
FACING_STATE = "create:facing"
POWERED_STATE = "create:powered"
POWER_STATE = "create:power"
LOCKED_STATE = "create_connected:locked"
WRENCH = "create:wrench"
LINKED_CONTROLLER = "create:linked_controller"
HONEYCOMB = "minecraft:honeycomb"
FACES = ("floor", "wall", "ceiling")
HORIZONTAL = ("north", "east", "south", "west")


_WOOD = ("random.wood_click", "random.wood_click", "wood")
_STONE = ("random.stone_click", "random.stone_click", "stone")
_CHERRY = ("click_on.cherry_wood_button", "click_off.cherry_wood_button", "cherry_wood")
_BAMBOO = ("click_on.bamboo_wood_button", "click_off.bamboo_wood_button", "bamboo_wood")
_NETHER = ("click_on.nether_wood_button", "click_off.nether_wood_button", "nether_wood")


class ButtonKind(object):

    def __init__(self, kind, vanilla, texture, sounds, pressTicks, arrows):
        self.kind = kind
        self.block = "create_connected:linked_%s_button" % kind
        self.vanilla = vanilla
        self.texture = texture
        self.soundOn, self.soundOff, self.soundSet = sounds
        self.pressTicks = pressTicks
        self.arrows = arrows

BUTTONS = (
    ButtonKind("oak", "minecraft:wooden_button", "oak_planks", _WOOD, 30, True),
    ButtonKind("spruce", "minecraft:spruce_button", "spruce_planks", _WOOD, 30, True),
    ButtonKind("birch", "minecraft:birch_button", "birch_planks", _WOOD, 30, True),
    ButtonKind("acacia", "minecraft:acacia_button", "acacia_planks", _WOOD, 30, True),
    ButtonKind("cherry", "minecraft:cherry_button", "cherry_planks", _CHERRY, 30, True),
    ButtonKind("jungle", "minecraft:jungle_button", "jungle_planks", _WOOD, 30, True),
    ButtonKind("dark_oak", "minecraft:dark_oak_button", "dark_oak_planks", _WOOD, 30, True),
    ButtonKind("crimson", "minecraft:crimson_button", "crimson_planks", _NETHER, 30, True),
    ButtonKind("warped", "minecraft:warped_button", "warped_planks", _NETHER, 30, True),
    ButtonKind("mangrove", "minecraft:mangrove_button", "mangrove_planks", _WOOD, 30, True),
    ButtonKind("bamboo", "minecraft:bamboo_button", "bamboo_planks", _BAMBOO, 30, True),
    ButtonKind("stone", "minecraft:stone_button", "create_connected:stone", _STONE, 20, False),
    ButtonKind("polished_blackstone", "minecraft:polished_blackstone_button", "polished_blackstone", _STONE, 20, False),
)
BUTTON_OF = {kind.block: kind for kind in BUTTONS}
BUTTON_FOR_VANILLA = {kind.vanilla: kind for kind in BUTTONS}
LEVER_SOUND = "random.lever_click"
PITCH_ON, PITCH_OFF = 0.6, 0.5
BLOCKS = tuple(kind.block for kind in BUTTONS) + (LEVER, ANALOG_LEVER)
VANILLA_BASES = tuple(kind.vanilla for kind in BUTTONS) + (VANILLA_LEVER,)


def baseOf(block):
    if block == LEVER:
        return VANILLA_LEVER
    if block == ANALOG_LEVER:
        return MAIN_ANALOG_LEVER
    kind = BUTTON_OF.get(block)
    return kind.vanilla if kind else None


def linkedFor(base):
    if base == VANILLA_LEVER:
        return LEVER
    if base == MAIN_ANALOG_LEVER:
        return ANALOG_LEVER
    kind = BUTTON_FOR_VANILLA.get(base)
    return kind.block if kind else None


_TO_Y_ROT = {"south": 0, "west": 90, "north": 180, "east": 270}
_OPPOSITE = {"north": "south", "south": "north", "east": "west", "west": "east"}
_HORIZONTAL_ANGLE = {"south": 0.0, "west": -90.0, "north": 180.0, "east": 90.0}
_X_ROT = {"floor": 0, "wall": 90, "ceiling": 180}
_TRANSMITTER_BOX = {"floor": ((11, 0, 2), (16, 1, 14)), "wall": ((0, 0, 2), (5, 1, 14)), "ceiling": ((0, 0, 2), (5, 1, 14))}
BUTTON_BOX = ((5, 0, 6), (11, 2, 10))
BUTTON_PRESSED_BOX = ((5, 0, 6), (11, 1, 10))
LEVER_BOX = ((5, 0, 4), (11, 6, 12))
SLOT_SCALE = 0.4975
SLOT_RADIUS = SLOT_SCALE / 3.5
_HULL_SLOT_RADIUS = SLOT_SCALE / 2
_HIT_MARGIN = 0.01 / 16
SIDES = {"down": 0, "up": 1, "north": 2, "south": 3, "west": 4, "east": 5}


def opposite(facing):
    return _OPPOSITE[facing]


def blockRotation(face, facing):
    return _X_ROT[face], _TO_Y_ROT[facing if face == "ceiling" else _OPPOSITE[facing]]


def _rotateX(point, degrees):
    a = math.radians(degrees)
    c, s = round(math.cos(a), 12), round(math.sin(a), 12)
    x, y, z = point
    return (x, y * c + z * s, -y * s + z * c)


def _rotateY(point, degrees):
    a = math.radians(degrees)
    c, s = round(math.cos(a), 12), round(math.sin(a), 12)
    x, y, z = point
    return (x * c - z * s, y, x * s + z * c)


def modelToWorld(point, face, facing):
    xRot, yRot = blockRotation(face, facing)
    p = (point[0] - 8.0, point[1] - 8.0, point[2] - 8.0)
    p = _rotateY(_rotateX(p, xRot), yRot)
    return (p[0] + 8.0, p[1] + 8.0, p[2] + 8.0)


def worldBox(box, face, facing):
    corners = [modelToWorld((x, y, z), face, facing) for x in (box[0][0], box[1][0]) for y in (box[0][1], box[1][1])
               for z in (box[0][2], box[1][2])]
    low = tuple(round(min(c[i] for c in corners) / 16.0, 6) for i in range(3))
    high = tuple(round(max(c[i] for c in corners) / 16.0, 6) for i in range(3))
    return low, high


def transmitterBox(face, facing):
    return worldBox(_TRANSMITTER_BOX[face], face, facing)


def baseBox(block, face, facing, powered):
    if block in (LEVER, ANALOG_LEVER):
        box = LEVER_BOX
    else:
        box = BUTTON_PRESSED_BOX if powered else BUTTON_BOX
    return worldBox(box, face, facing)


def pickBoxes(block, face, facing, powered):
    return [low + high for low, high in (baseBox(block, face, facing, powered), transmitterBox(face, facing))]


def pickSlots(face, facing, locked):
    if locked:
        return []
    return [(slotCenter(face, facing, first, False), SLOT_RADIUS, plateSide(face, facing)) for first in (True, False)]


def _outsideModule(face, facing, localHit):
    low, high = transmitterBox(face, facing)
    return not all(low[i] - _HIT_MARGIN <= localHit[i] <= high[i] + _HIT_MARGIN for i in range(3))


def slotCenter(face, facing, first, locked):
    lift = 0.5 if locked else 1.0
    if face == "floor":
        x, y, z = 2.5, 0.1 + lift, 10.5 if first else 5.5
    elif face == "wall":
        x, y, z = 13.5, 10.5 if first else 5.5, 0.1 + lift
    else:
        x, y, z = 2.5, 15.9 - lift, 5.5 if first else 10.5
    angle = math.radians(_HORIZONTAL_ANGLE[facing])
    dx, dz = x - 8.0, z - 8.0
    c, s = math.cos(angle), math.sin(angle)
    return ((8.0 + dx * c + dz * s) / 16.0, y / 16.0, (8.0 + dz * c - dx * s) / 16.0)


BASE, MODULE, FIRST, SECOND = "base", "module", "first", "second"
SLOTS = (FIRST, SECOND)


def clickTarget(block, face, facing, localHit, dualHit=None, nearest=False):
    centers = [slotCenter(face, facing, first, False) for first in (True, False)]
    if dualHit is None:
        first, base = _hullSlot(localHit, centers), _outsideModule(face, facing, localHit)
    else:
        toBase, toModule = [_apart(localHit, box) for box in pickBoxes(block, face, facing, False)]
        base = toBase < toModule
        first = None if base else dualHit(localHit, centers[0], centers[1], SLOT_SCALE, nearest)
    if first is not None:
        return FIRST if first else SECOND
    return BASE if base else MODULE


def _apart(point, box):
    return sum(max(box[axis] - point[axis], 0.0, point[axis] - box[axis + 3]) ** 2 for axis in range(3))


def _hullSlot(localHit, centers):
    toFirst, toSecond = [math.sqrt(sum((localHit[axis] - center[axis]) ** 2 for axis in range(3))) for center in centers]
    return toFirst < toSecond if min(toFirst, toSecond) < _HULL_SLOT_RADIUS else None


def passesToItem(target, locked, sneaking, itemName):
    if locked or itemName in (HONEYCOMB, WRENCH, LINKED_CONTROLLER) or target == BASE:
        return False
    return bool(sneaking) or target == MODULE


_NORMALS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))


def deployerSlot(face, facing, clickedFace):
    first, second = slotCenter(face, facing, True, False), slotCenter(face, facing, False, False)
    normal = _NORMALS[clickedFace]
    return sum((first[axis] - second[axis]) * normal[axis] for axis in range(3)) > 1e-6


def plateSide(face, facing):
    if face == "floor":
        return SIDES["up"]
    if face == "ceiling":
        return SIDES["down"]
    return SIDES[facing]


def supportSide(face, facing):
    if face == "floor":
        return "down"
    if face == "ceiling":
        return "up"
    return _OPPOSITE[facing]


def itemPose(face, facing):
    if face == "floor":
        return "floor", _OPPOSITE[facing]
    return face, facing


def plateNormal(face, facing):
    if face == "floor":
        return (0, 1, 0)
    if face == "ceiling":
        return (0, -1, 0)
    return {"north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0)}[facing]


_BUTTON_DIRECTION = {2: "north", 3: "south", 4: "west", 5: "east"}
_DIRECTION_OF = {"north": 2, "south": 3, "west": 4, "east": 5}
_LEVER_WALL = ("north", "south", "west", "east")
_AXIS_OF = {"north": "north_south", "south": "north_south", "east": "east_west", "west": "east_west"}


def _onAxis(axis, playerFacing):
    if playerFacing in HORIZONTAL and _AXIS_OF[playerFacing] == axis:
        return playerFacing
    return "north" if axis == "north_south" else "east"


def fromVanillaButton(states, playerFacing):
    direction = int(states.get("facing_direction", 1))
    facing = playerFacing if playerFacing in HORIZONTAL else "north"
    if direction == 0:
        face = "ceiling"
    elif direction == 1:
        face = "floor"
    else:
        face, facing = "wall", _BUTTON_DIRECTION.get(direction, "north")
    return face, facing, bool(states.get("button_pressed_bit"))


def toVanillaButton(face, facing, powered):
    direction = 0 if face == "ceiling" else 1 if face == "floor" else _DIRECTION_OF[facing]
    return {"facing_direction": direction, "button_pressed_bit": bool(powered)}


def fromVanillaLever(states, playerFacing):
    direction = str(states.get("lever_direction", "up_north_south"))
    powered = bool(states.get("open_bit"))
    if direction in _LEVER_WALL:
        return "wall", direction, powered
    if direction.startswith("up_"):
        return "floor", _onAxis(direction[3:], playerFacing), powered
    return "ceiling", _onAxis(direction[5:], playerFacing), powered


def converted(base, states, playerFacing):
    if base == MAIN_ANALOG_LEVER:
        face, facing, extra = states.get(FACE_STATE), states.get(FACING_STATE), {POWER_STATE: 0}
    elif base == VANILLA_LEVER:
        face, facing, powered = fromVanillaLever(states, playerFacing)
        extra = {POWERED_STATE: powered}
    elif base in BUTTON_FOR_VANILLA:
        face, facing, _powered = fromVanillaButton(states, playerFacing)
        extra = {POWERED_STATE: False}
    else:
        return None
    if face not in FACES or facing not in HORIZONTAL:
        return None
    return linkedFor(base), dict(extra, **{FACE_STATE: face, FACING_STATE: facing, LOCKED_STATE: False})


def toVanillaLever(face, facing, powered):
    if face == "wall":
        direction = facing
    else:
        direction = ("up_" if face == "floor" else "down_") + _AXIS_OF[facing]
    return {"lever_direction": direction, "open_bit": bool(powered)}
