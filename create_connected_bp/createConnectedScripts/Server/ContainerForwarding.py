# -*- coding: utf-8 -*-

from ..CreateSDK.Funnels import FunnelContainerRegistry
from ..CreateSDK.Inventory import afterNativeWrite, extractFromSlot, getAllSlots, getContainerSize, insertItem
from ..CreateSDK.ServerKinetics import ServerWorld
from ..QuModLibs.Server import levelId, serverApi
from ..Shared.InventoryPorts import planExtraction

compFactory = serverApi.GetEngineCompFactory()

_busy = set()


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


@_guarded(dict)
def extract(pos, dimensionId, target, itemComp, amount, simulate, predicate=None, exactly=False):
    targetPos, face = target
    handler = FunnelContainerRegistry.get(_blockNameAt(targetPos, dimensionId))
    if handler is not None:
        result = _extractFromHandler(handler, targetPos, dimensionId, itemComp, amount, simulate, predicate, exactly,
                                     face)
        if result is not None:
            return result
    return _extractFromContainer(handler, targetPos, dimensionId, itemComp, amount, simulate, predicate, exactly)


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
    items = [(slot, itemComp.GetContainerItem(targetPos, slot, dimensionId, True)) for slot in slots]
    plan, template, total = planExtraction(items, amount, predicate, exactly)
    if template is None or total <= 0:
        return {}
    if not simulate:
        current = dict(items)
        for slot, take in plan:
            item = dict(current[slot])
            left = item.get("count", 0) - take
            if left > 0:
                item["count"] = left
            itemComp.SpawnItemToContainer(item if left > 0 else {}, slot, targetPos, dimensionId)
        afterNativeWrite(targetPos, dimensionId)
        if handler is not None:
            for slot, _take in plan:
                handler.onSlotChanged(targetPos, dimensionId, slot, itemComp)
    template["count"] = total
    return template


@_guarded(0)
def size(pos, dimensionId, target):
    return getContainerSize(target[0], dimensionId)


@_guarded(list)
def slots(pos, dimensionId, target):
    return getAllSlots(target[0], dimensionId)


@_guarded(0)
def takeFromSlot(pos, dimensionId, target, slot, amount, simulate):
    return extractFromSlot(target[0], dimensionId, slot, amount, simulate=simulate)


@_guarded(None)
def endpoints(pos, dimensionId, target):
    funnelSystem = ServerWorld().getSystem("FunnelSystem")
    if funnelSystem is None:
        return None
    return funnelSystem.describeContainerTransactionEndpoints(target[0], dimensionId)
