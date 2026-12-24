# -*- coding: utf-8 -*-

PORT = "create_connected:inventory_access_port"
COMPONENT = "CreateConnectedInventoryPortComponent"

TARGET_STATE = "create:target"
FACING_STATE = "create:facing"
ATTACHED_STATE = "create_connected:attached"

BRIDGE = "create_connected:inventory_bridge"
BRIDGE_COMPONENT = "CreateConnectedInventoryBridgeComponent"
AXIS_STATE = "create:axis"
ATTACHED_NEGATIVE_STATE = "create_connected:attached_negative"
ATTACHED_POSITIVE_STATE = "create_connected:attached_positive"
AXES = ("x", "y", "z")

FORWARDING_BLOCKS = frozenset((PORT, BRIDGE))

FACE_NAMES = ("down", "up", "north", "south", "west", "east")
OPPOSITE = {"down": "up", "up": "down", "north": "south", "south": "north", "west": "east", "east": "west"}


def isAttached(powered, targetIsContainer, targetName):
    return not powered and targetIsContainer and targetName not in FORWARDING_BLOCKS


def sameKind(a, b):
    return (a.get("newItemName") == b.get("newItemName") and a.get("newAuxValue", 0) == b.get("newAuxValue", 0)
            and (a.get("userData") or {}) == (b.get("userData") or {}))


class LazySlots(object):

    def __init__(self, slots, read):
        self.slots = list(slots)
        self.seen = {}
        self._read = read

    def __iter__(self):
        for slot in self.slots:
            if slot not in self.seen:
                self.seen[slot] = self._read(slot)
            yield slot, self.seen[slot]


def isStocked(item):
    return bool(item) and item.get("count", 0) > 0 and item.get("newItemName") not in (None, "", "minecraft:air")


def planExtraction(slots, amount, predicate=None, exactly=False):
    skipped = set()
    while True:
        plan, template, total = [], None, 0
        for slot, item in slots:
            if slot in skipped or not item:
                continue
            count = item.get("count", 0)
            if count <= 0 or item.get("newItemName") in (None, "", "minecraft:air"):
                continue
            if predicate is not None and not predicate(item):
                continue
            if template is not None and not sameKind(item, template):
                continue
            take = min(count, amount - total)
            if template is None:
                template = dict(item)
            plan.append((slot, take))
            total += take
            if total >= amount:
                break
        if exactly and template is not None and total < amount:
            skipped.update(slot for slot, _take in plan)
            continue
        return plan, template, total


_AXIS_ENDS = {"x": ("west", "east"), "y": ("down", "up"), "z": ("north", "south")}
_AXIS_OF_FACE = {"down": "y", "up": "y", "north": "z", "south": "z", "west": "x", "east": "x"}


def axisEnds(axis):
    return _AXIS_ENDS[axis]


def axisOfFace(face):
    return _AXIS_OF_FACE[face]


def placedPortStates(directions, horizontal, holdsItems):
    toward = next((face for face in directions if holdsItems(face)), OPPOSITE[directions[0]])
    if _AXIS_OF_FACE[toward] == "y":
        return "ceiling" if toward == "up" else "floor", horizontal
    return "wall", toward


def placedAxis(directions, holdsItems):
    return _AXIS_OF_FACE[next((face for face in directions if holdsItems(face)), directions[0])]


def rotatedAxis(axis, clickedFace):
    around = _AXIS_OF_FACE[clickedFace]
    if around == axis:
        return axis
    return [other for other in AXES if other not in (axis, around)][0]


def bridgeAccepts(selfPass, otherPass, selfEmpty, otherEmpty):
    return selfPass and not (otherPass and selfEmpty and not otherEmpty)


_EDGE = 15.5 / 16
_SLOT_CENTERS = {
    "south": (0.5, _EDGE, _EDGE),
    "north": (0.5, _EDGE, 1 - _EDGE),
    "east": (_EDGE, _EDGE, 0.5),
    "west": (1 - _EDGE, _EDGE, 0.5),
    "up": (0.5, _EDGE, _EDGE),
    "down": (0.5, 1 - _EDGE, _EDGE),
}
SLOT_HIT_RADIUS = 0.25
CLIPBOARD = "create:clipboard"
NOT_FILTERS = frozenset(("create:wrench", "create:mechanical_arm"))


def bridgeSlotCenter(side):
    return _SLOT_CENTERS[side]


def clickedFace(click):
    best = (float("inf"), "up")
    for axis, (low, high) in enumerate((("west", "east"), ("down", "up"), ("north", "south"))):
        for edge, face in ((0.0, low), (1.0, high)):
            distance = abs(click[axis] - edge)
            if distance < best[0]:
                best = (distance, face)
    return best[1]


def bridgeSlotHit(axis, click):
    face = clickedFace(click)
    if face not in _AXIS_ENDS[axis]:
        return None
    center = _SLOT_CENTERS[face]
    if sum((click[i] - center[i]) ** 2 for i in range(3)) < SLOT_HIT_RADIUS ** 2:
        return face
    return None


_HORIZONTAL = ("north", "east", "south", "west")


def _targetDirection(target, facing):
    return {"ceiling": "up", "floor": "down"}.get(target, facing)


def transformPortStates(states, transform):
    out = dict(states)
    target, facing = states.get(TARGET_STATE), states.get(FACING_STATE)
    if target not in ("floor", "wall", "ceiling") or facing not in _HORIZONTAL:
        return out
    if transform.axis == "y":
        out[FACING_STATE] = transform.apply(facing)
        return out
    turned = transform.apply(_targetDirection(target, facing))
    if turned in ("up", "down"):
        out[TARGET_STATE] = "ceiling" if turned == "up" else "floor"
    else:
        out[TARGET_STATE], out[FACING_STATE] = "wall", turned
    return out
