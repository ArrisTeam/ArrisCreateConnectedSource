# -*- coding: utf-8 -*-

from ..CreateSDK.Funnels import FunnelContainerRegistry
from ..CreateSDK.Inventory import (afterNativeWrite, extractFromSlot, getAllSlots, getContainerSize, insertItem,
                                   simulateInsertAll)
from ..CreateSDK.ServerKinetics import ServerWorld
from ..QuModLibs.Server import levelId, serverApi
from ..Shared.InventoryPorts import LazySlots, isStocked, planExtraction

compFactory = serverApi.GetEngineCompFactory()

EMPTY_TRUSTED = 20
EMPTY_LIMIT = 512
_busy = set()
_empty = {}


def _guarded(default):
    def wrap(fn):
        def run(pos, dimensionId, *args, **kwargs):
            key = (dimensionId, tuple(pos))
            if key in _busy:
                return default() if callable(default) else default
            _busy.add(key)
            try:
                return fn(pos, dimensionId, *args, **kwargs)
            finally:
                _busy.discard(key)
        run.__name__ = fn.__name__
        return run
    return wrap


def _blockNameAt(pos, dimensionId):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(tuple(pos), dimensionId) or {}).get("name", "")


@_guarded(0)
def insert(pos, dimensionId, target, itemDict, simulate):
    targetPos, face = target
    remaining = insertItem(targetPos, dimensionId, itemDict, fromDirection=face, simulate=simulate)
    return max(0, itemDict.get("count", 0) - remaining)


@_guarded(None)
def _simulateInsertAll(pos, dimensionId, target, items):
    return simulateInsertAll(target[0], dimensionId, items, fromDirection=target[1])


def leftover(pos, dimensionId, target, items):
    left = _simulateInsertAll(pos, dimensionId, target, items)
    return items if left is None else left


@_guarded(dict)
def extract(pos, dimensionId, target, itemComp, amount, simulate, predicate=None, exactly=False):
    targetPos, face = target
    blockName = _blockNameAt(targetPos, dimensionId)
    handler = FunnelContainerRegistry.get(blockName)
    if handler is not None:
        result = _extractFromHandler(handler, targetPos, dimensionId, itemComp, amount, simulate, predicate, exactly,
                                     face)
        if result is not None:
            return result
    elif _stillEmpty(targetPos, dimensionId, blockName):
        return {}
    items, result = _extractFromContainer(handler, targetPos, dimensionId, itemComp, amount, simulate, predicate, exactly)
    if handler is None and not result:
        _rememberEmpty(targetPos, dimensionId, blockName, items)
    return result


def _extractFromHandler(handler, targetPos, dimensionId, itemComp, amount, simulate, predicate, exactly, face):
    kwargs = {}
    if getattr(handler, "acceptsExtractDirection", False):
        kwargs["fromDirection"] = face
    if getattr(handler, "acceptsPredicate", False):
        result = handler.extractItem(targetPos, dimensionId, itemComp, amount, simulate=simulate, predicate=predicate,
                                     exactly=exactly, **kwargs)
        if result is None:
            return None
        return result if result and result.get("count", 0) > 0 else {}
    probe = handler.extractItem(targetPos, dimensionId, itemComp, amount, simulate=True, **kwargs)
    if probe is None:
        return None
    if not probe or probe.get("count", 0) <= 0:
        return {}
    if (predicate is not None and not predicate(probe)) or (exactly and probe.get("count", 0) < amount):
        return {}
    if simulate:
        return probe
    return handler.extractItem(targetPos, dimensionId, itemComp, amount, simulate=False, **kwargs) or {}


def _extractFromContainer(handler, targetPos, dimensionId, itemComp, amount, simulate, predicate, exactly):
    slots = handler.getExtractableSlots(targetPos, dimensionId, itemComp) if handler is not None else None
    if slots is None:
        slots = range(itemComp.GetContainerSize(targetPos, dimensionId) or 0)
    items = LazySlots(slots, lambda slot: itemComp.GetContainerItem(targetPos, slot, dimensionId, True))
    plan, template, total = planExtraction(items, amount, predicate, exactly)
    if template is None or total <= 0:
        return items, {}
    if not simulate:
        for slot, take in plan:
            item = dict(items.seen[slot])
            left = item.get("count", 0) - take
            if left > 0:
                item["count"] = left
            itemComp.SpawnItemToContainer(item if left > 0 else {}, slot, targetPos, dimensionId)
        afterNativeWrite(targetPos, dimensionId)
        if handler is not None:
            for slot, _take in plan:
                handler.onSlotChanged(targetPos, dimensionId, slot, itemComp)
    template["count"] = total
    return items, template


def _holdsNothing(data):
    items = data.get("Items") if isinstance(data, dict) else None
    return isinstance(items, list) and not items


def _emptyByNbt(pos, dimensionId):
    blockInfo = compFactory.CreateBlockInfo(levelId)
    data = blockInfo.GetBlockEntityData(dimensionId, pos)
    if not _holdsNothing(data):
        return False
    if "pairx" not in data:
        return True
    x, z = [value.get("__value__") if isinstance(value, dict) else value for value in (data["pairx"], data.get("pairz"))]
    if x is None or z is None:
        return False
    return _holdsNothing(blockInfo.GetBlockEntityData(dimensionId, (int(x), pos[1], int(z))))


def _stillEmpty(pos, dimensionId, blockName):
    key = (dimensionId, tuple(pos))
    record = _empty.get(key)
    if record is None:
        return False
    if record[0] == blockName and record[1] > 0 and _emptyByNbt(pos, dimensionId):
        record[1] -= 1
        return True
    del _empty[key]
    return False


def _rememberEmpty(pos, dimensionId, blockName, items):
    if not items.slots or len(items.seen) < len(items.slots) or any(isStocked(item) for item in items.seen.values()) \
            or not _emptyByNbt(pos, dimensionId):
        return
    if len(_empty) >= EMPTY_LIMIT:
        _empty.clear()
    _empty[(dimensionId, tuple(pos))] = [blockName, EMPTY_TRUSTED]


@_guarded(0)
def size(pos, dimensionId, target):
    return getContainerSize(target[0], dimensionId)


@_guarded(list)
def slots(pos, dimensionId, target):
    return getAllSlots(target[0], dimensionId)


@_guarded(0)
def takeFromSlot(pos, dimensionId, target, slot, amount, simulate):
    return extractFromSlot(target[0], dimensionId, slot, amount, simulate=simulate)


def isRegistered(target, dimensionId):
    return FunnelContainerRegistry.get(_blockNameAt(target[0], dimensionId)) is not None


@_guarded(None)
def endpoints(pos, dimensionId, target, moving=None):
    funnelSystem = ServerWorld().getSystem("FunnelSystem")
    if funnelSystem is None:
        return None
    return funnelSystem.describeContainerTransactionEndpoints(target[0], dimensionId, moving)
