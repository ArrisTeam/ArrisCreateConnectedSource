# -*- coding: utf-8 -*-

from ..CreateSDK.BuildPermission import mayBuild
from ..CreateSDK.ClientConsumedUse import register as registerConsumedUse
from ..CreateSDK.ClientFilterDisplay import displayTransform, isBlockItem, registerDisplayDrop, unregisterDisplayDrop
from ..CreateSDK.ClientFluidUse import _isSneaking, registerItemUseOnInterceptor
from ..CreateSDK.ClientWorldAccess import ClientWorld
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Faces import sidedSlotCenter
from ..CreateSDK.FilterSlots import parseCustomData
from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import InventoryPorts
from ..Shared.InventoryPortsEcs import registerBridgeBlocks

compFactory = clientApi.GetEngineCompFactory()
_itemComp = compFactory.CreateItem(levelId)

FILTER_ITEM = "create:filter"
SYSTEM_PRIORITY = 521
FILTER_TITLE = u"过滤器"
TIP_SET = u"单击物品以设置"
TIP_REPLACE = u"单击物品以替换"


def _endPrefix(axis, face):
    if axis not in InventoryPorts.AXES:
        return None
    negative, positive = InventoryPorts.axisEnds(axis)
    return "negative" if face == negative else "positive" if face == positive else None


def _filterOf(comp, prefix):
    name = getattr(comp, prefix + "Item")
    return (name, getattr(comp, prefix + "Aux"), getattr(comp, prefix + "Data")) if name else None


def _displayItem(shown):
    name, aux, data = shown
    item = {"itemName": name, "count": 1, "auxValue": aux}
    if name != FILTER_ITEM and data:
        userData = parseCustomData(data)
        if userData:
            item["userData"] = userData
    return item


def _spawn(entity, face, shown):
    blockPos = tuple(int(v) for v in entity.blockPos)
    mine, theirs = InventoryPorts.bridgeSlotCenter(face), sidedSlotCenter(face)
    shifted = tuple(blockPos[i] + mine[i] - theirs[i] for i in range(3))
    pos, rotation, scale = displayTransform(shifted, face, "south", isBlockItem(shown[0], shown[1]))
    dropId = _itemComp.AddDropItemToWorld(_displayItem(shown), entity.dimensionId, pos, 0, 0)
    if not dropId:
        return None
    registerDisplayDrop(dropId)
    compFactory.CreateModel(dropId).SetEntityShadowShow(False)
    _itemComp.SetDropItemTransform(dropId, pos, rotation, scale)
    return dropId


def _registerSystem():
    @registerSystem("ClientWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedInventoryBridgeFilterDisplaySystem(System):
        requiredComponents = [InventoryPorts.BRIDGE_COMPONENT]

        def __init__(self, world):
            super(CreateConnectedInventoryBridgeFilterDisplaySystem, self).__init__(world)
            self._drops = {}
            self._shown = {}

        def onEntityRemoved(self, entity):
            self._forget(entity.id)
            super(CreateConnectedInventoryBridgeFilterDisplaySystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            self._forget(entity.id)
            super(CreateConnectedInventoryBridgeFilterDisplaySystem, self).onEntitySilentRemoved(entity)

        def onDimensionChanged(self, toDimensionId):
            self._drops.clear()
            self._shown.clear()

        def update(self, dt=0):
            for entity in list(self._matchedEntities):
                if not entity.active or entity.blockPos is None:
                    continue
                comp = entity.getComponent(InventoryPorts.BRIDGE_COMPONENT)
                state = (comp.axis, _filterOf(comp, "negative"), _filterOf(comp, "positive"))
                if self._shown.get(entity.id) != state:
                    self._rebuild(entity, state)

        def _rebuild(self, entity, state):
            self._clear(entity.id)
            self._shown[entity.id] = state
            axis = state[0]
            if axis not in InventoryPorts.AXES:
                return
            drops = []
            for face, shown in zip(InventoryPorts.axisEnds(axis), state[1:]):
                dropId = _spawn(entity, face, shown) if shown else None
                if dropId:
                    drops.append(dropId)
            self._drops[entity.id] = drops

        def _clear(self, entityId):
            for dropId in self._drops.pop(entityId, ()):
                unregisterDisplayDrop(dropId)
                _itemComp.DeleteClientDropItemEntity(dropId)

        def _forget(self, entityId):
            self._clear(entityId)
            self._shown.pop(entityId, None)


def _slotOffset(view, side):
    face = InventoryPorts.FACE_NAMES[side]
    if _endPrefix(view.value(InventoryPorts.BRIDGE_COMPONENT, "axis", ""), face) is None:
        return None
    return InventoryPorts.bridgeSlotCenter(face)


def _hasFilter(view, side):
    prefix = _endPrefix(view.value(InventoryPorts.BRIDGE_COMPONENT, "axis", ""), InventoryPorts.FACE_NAMES[side])
    return bool(prefix and view.value(InventoryPorts.BRIDGE_COMPONENT, prefix + "Item", ""))


def _tip(view, side):
    return [FILTER_TITLE, TIP_REPLACE if _hasFilter(view, side) else TIP_SET]


def _registerValueBoxes(ext):
    if not ext.hasCapability("value_box_registration"):
        return
    boxes = ext.valueBoxes
    extra = {"tip": _tip} if ext.hasCapability("value_box_tips") else {}
    slot = boxes.box("filter", boxes.FILTER, offset=_slotOffset, hasFilter=_hasFilter, **extra)
    result = boxes.register([InventoryPorts.BRIDGE], [slot])
    if not (result or {}).get("ok"):
        diagnostic("inventory bridge filter slots not registered: %s" % (result or {}).get("error"))


def _onSlot(blockPos, hit, itemName, sneaking):
    if sneaking or itemName == InventoryPorts.CLIPBOARD or not mayBuild(clientApi, clientApi.GetLocalPlayerId()):
        return False
    entity = ClientWorld().getEntityByPos(tuple(blockPos), compFactory.CreateGame(levelId).GetCurrentDimension())
    comp = entity.getComponent(InventoryPorts.BRIDGE_COMPONENT) if entity is not None else None
    return comp is not None and comp.axis in InventoryPorts.AXES and InventoryPorts.bridgeSlotHit(comp.axis, hit) is not None


def _usesUp(click):
    return _onSlot(click.pos, click.hit, click.itemName, click.sneaking)


def _intercept(args):
    if args.get("blockName", "") != InventoryPorts.BRIDGE:
        return False
    held = compFactory.CreateItem(clientApi.GetLocalPlayerId()).GetCarriedItem() or {}
    return _onSlot((args["x"], args["y"], args["z"]), (args["clickX"], args["clickY"], args["clickZ"]), held.get("newItemName", ""),
                   _isSneaking())


def registerInventoryBridgesClient(ctx):
    registerBridgeBlocks(ctx.ext)
    registerItemUseOnInterceptor(_intercept)
    _registerValueBoxes(ctx.ext)
    _registerSystem()


def registerConsumedUseClient(_ctx):
    registerConsumedUse(InventoryPorts.BRIDGE, _usesUp, early=True)
