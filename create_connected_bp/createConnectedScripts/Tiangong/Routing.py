# -*- coding: utf-8 -*-

from ..Shared import BrassChute, InventoryPorts

FILTERS = ("_bhv:CreateConnectedBridgeNegativeFilter", "_bhv:CreateConnectedBridgePositiveFilter")
ATTACHED = (InventoryPorts.ATTACHED_NEGATIVE_STATE, InventoryPorts.ATTACHED_POSITIVE_STATE)
EXTRACTION = BrassChute.EXTRACTION_AMOUNT


def _itemName(value):
    value = value or {}
    return value.get("newItemName") or value.get("itemName") or ""


def _itemAux(value):
    return value.get("newAuxValue", value.get("auxValue", 0))


def _filterBehaviours(entity):
    container = entity.getComponent("BehaviourComponent")
    if container is None:
        return None
    found = [container.getBehaviour(key.split(":", 1)[1]) for key in FILTERS]
    return None if None in found else found


def readFilters(entity, fields):
    behaviours = _filterBehaviours(entity)
    if behaviours is None:
        raise ValueError("inventory bridge filters are not ready")
    for key, behaviour in zip(FILTERS, behaviours):
        value = {}
        behaviour.write(value)
        fields[key] = value


def restore(pos, dimension, fields):
    from ..CreateSDK.ItemData import encode as encodeNative
    from ..CreateSDK.ServerKinetics import ServerWorld

    world = ServerWorld()
    entity = world.getEntityByPos(tuple(pos), dimension)
    if entity is None or not entity.active or entity.blockName != InventoryPorts.BRIDGE:
        return False
    behaviours = _filterBehaviours(entity)
    if behaviours is None:
        return False
    for key, behaviour in zip(FILTERS, behaviours):
        if fields.get(key):
            behaviour.read(encodeNative(fields[key]))
        elif key in fields:
            behaviour.clearFilter()
    world.persistEntity(entity)
    world.syncEntity(entity, True)
    return True


def physical(fields):
    from ..CreateSDK.FilterSlots import physicalFilterOf
    from ..CreateSDK.ItemData import encode as encodeNative

    stack = physicalFilterOf(fields.get("filterStack", ""), fields.get("filterItem", ""), fields.get("filterCustomData", ""))
    return encodeNative(stack) if stack else None


def paidFilter(item):
    from ..CreateSDK.FilterSlots import extractFilterCustomData, filterStackOf
    from ..CreateSDK.ItemData import encode as encodeNative

    one = encodeNative(dict(item, count=1))
    one["newItemName"], one["newAuxValue"] = _itemName(one), _itemAux(one)
    return {"filterItem": one["newItemName"], "filterAux": one["newAuxValue"],
            "filterCustomData": extractFilterCustomData(one), "filterStack": filterStackOf(one)}


def editFilter(bits, fields, hit, item):
    from ..CreateSDK.FilterSlots import isFilterItem

    axis = bits[InventoryPorts.AXIS_STATE]
    side = InventoryPorts.bridgeSlotHit(axis, hit)
    if side is None:
        return None
    key = FILTERS[InventoryPorts.axisEnds(axis).index(side)]
    old = physical(fields.get(key) or {})
    name = _itemName(item)
    if name in ("", "minecraft:air"):
        fields[key] = {}
        return False, old
    fields[key] = paidFilter(item)
    return isFilterItem(name), old


def faces(name, bits):
    if name == InventoryPorts.PORT:
        return (InventoryPorts._targetDirection(bits[InventoryPorts.TARGET_STATE], bits[InventoryPorts.FACING_STATE]),)
    return InventoryPorts.axisEnds(bits[InventoryPorts.AXIS_STATE])


def targets(name, bits, fields, item=None):
    choices = faces(name, bits)
    if name == InventoryPorts.PORT or not item:
        return choices
    from ..CreateSDK.FilterSlots import testFilter

    slots = [fields.get(key) or {} for key in FILTERS]
    passes = [testFilter(slot.get("filterItem", ""), slot.get("filterAux", 0), slot.get("filterCustomData", ""),
                         _itemName(item), _itemAux(item), item.get("userData")) for slot in slots]
    empty = [not slot.get("filterItem") for slot in slots]
    return tuple(choice for index, choice in enumerate(choices) if InventoryPorts.bridgeAccepts(
        passes[index], passes[1 - index], empty[index], empty[1 - index]))


def connect(name, bits, fields, powered, neighbours):
    port = name == InventoryPorts.PORT
    fields[(InventoryPorts.COMPONENT if port else InventoryPorts.BRIDGE_COMPONENT) + ":powered"] = bool(powered)
    states = (InventoryPorts.ATTACHED_STATE,) if port else ATTACHED
    return {state: InventoryPorts.isAttached(powered, bool(target), target) for state, target in zip(states, neighbours)}


def wrench(name, bits, face):
    if name == InventoryPorts.PORT:
        from ..CreateSDK.Faces import directedWrench

        target, facing = directedWrench(bits[InventoryPorts.TARGET_STATE], bits[InventoryPorts.FACING_STATE],
                                        InventoryPorts.FACE_NAMES[face])
        return {InventoryPorts.TARGET_STATE: target, InventoryPorts.FACING_STATE: facing}
    if name == InventoryPorts.BRIDGE:
        axis = InventoryPorts.rotatedAxis(bits[InventoryPorts.AXIS_STATE], InventoryPorts.FACE_NAMES[face])
        return {InventoryPorts.AXIS_STATE: axis}
    shape = bits.get("create:shape", "normal")
    if shape == "intersection":
        return None
    if shape != "encased" and bits.get("minecraft:facing_direction", "down") not in ("down", "up"):
        return {}
    return {"create:shape": "window" if shape == "normal" else "normal"}


def item(raw):
    from ..CreateSDK.ItemData import deserializeItemDict

    return deserializeItemDict(raw) if raw else None


def encode(value):
    from ..CreateSDK.ItemData import encode as encodeNative, serializeItemDict

    return serializeItemDict(encodeNative(value)) if value else ""


def items(raw):
    from ..CreateSDK.ItemData import deserializeItemList

    return deserializeItemList(raw)


def encodeItems(values):
    from ..CreateSDK.ItemData import encode as encodeNative, serializeItemList

    return serializeItemList(encodeNative(values))


def motion(push, pull):
    from ..CreateSDK.ServerChutes import _getItemMotion

    return _getItemMotion(push, pull)
