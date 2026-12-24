# -*- coding: utf-8 -*-

from ..CreateSDK.ClientConsumedUse import register as registerConsumedUse
from ..CreateSDK.ClientFilterDisplay import isBlockItem, registerDisplayDrop, unregisterDisplayDrop
from ..CreateSDK.ClientScreens import clickPick, isTapPick, registerItemPass
from ..CreateSDK.ClientWorldAccess import ClientWorld
from ..CreateSDK.DualSlots import hit as dualHit
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.FrequencyHolders import client as frequencyHolders
from ..CreateSDK.ItemData import deserializeItemDict
from ..CreateSDK.LinkDisplay import (BLOCK_CENTER, BLOCK_SCALE, FLAT_ITEM_SIZE, FLAT_PUSH, ITEM_SCALE, UPRIGHT,
                                     javaRotation, molangValues, placardItemAngles, placardItemUp)
from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import LinkedTransmitters as Rules
from ..Shared.LinkedTransmittersEcs import registerBlocks, registerPickBoxes, viewOrientation

compFactory = clientApi.GetEngineCompFactory()
_itemComp = compFactory.CreateItem(levelId)
_blockInfo = compFactory.CreateBlockInfo(levelId)

SYSTEM_PRIORITY = 522
ANALOG_COMPONENT = "AnalogLeverComponent"
HANDLE_SET = "variable.al_set"
HANDLE_RECHECK = 10
FIRST_TITLE = u"频率 #1"
SECOND_TITLE = u"频率 #2"
TIP_SET = u"单击物品以设置"
TIP_REPLACE = u"单击物品以替换"


def _field(first):
    return "freqFirst" if first else "freqLast"


def _orientation(face, facing):
    return (face, facing) if face in Rules.FACES and facing in Rules.HORIZONTAL else None


def displayTransform(blockPos, face, facing, first, locked, isBlock):
    poseFace, poseFacing = Rules.itemPose(face, facing)
    yaw, pitch = placardItemAngles(poseFace, poseFacing)
    slot = Rules.slotCenter(face, facing, first, locked)
    center = [blockPos[i] + slot[i] for i in range(3)]
    if isBlock:
        center[1] -= BLOCK_CENTER * BLOCK_SCALE
        return tuple(center), javaRotation(UPRIGHT, yaw, pitch), BLOCK_SCALE
    normal = Rules.plateNormal(face, facing)
    up = placardItemUp(poseFace, poseFacing)
    half = FLAT_ITEM_SIZE / 2.0
    pos = tuple(center[i] + normal[i] * FLAT_PUSH - up[i] * half for i in range(3))
    return pos, javaRotation(UPRIGHT, yaw + 180, -pitch), ITEM_SCALE


def _spawn(entity, face, facing, first, locked, item):
    name, aux = item.get("newItemName", ""), item.get("newAuxValue", 0)
    blockPos = tuple(int(v) for v in entity.blockPos)
    pos, rotation, scale = displayTransform(blockPos, face, facing, first, locked, isBlockItem(name, aux))
    shown = {"itemName": name, "count": 1, "auxValue": aux}
    if item.get("userData"):
        shown["userData"] = item["userData"]
    dropId = _itemComp.AddDropItemToWorld(shown, entity.dimensionId, pos, 0, 0)
    if not dropId:
        return None
    registerDisplayDrop(dropId)
    compFactory.CreateModel(dropId).SetEntityShadowShow(False)
    _itemComp.SetDropItemTransform(dropId, pos, rotation, scale)
    return dropId


def _registerSystem():
    @registerSystem("ClientWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedLinkedTransmitterDisplaySystem(System):
        requiredComponents = [Rules.COMPONENT]

        def __init__(self, world):
            super(CreateConnectedLinkedTransmitterDisplaySystem, self).__init__(world)
            self._drops = {}
            self._shown = {}

        def onEntityRemoved(self, entity):
            self._forget(entity.id)
            super(CreateConnectedLinkedTransmitterDisplaySystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            self._forget(entity.id)
            super(CreateConnectedLinkedTransmitterDisplaySystem, self).onEntitySilentRemoved(entity)

        def onDimensionChanged(self, toDimensionId):
            self._drops.clear()
            self._shown.clear()

        def update(self, dt=0):
            for entity in list(self._matchedEntities):
                if not entity.active or entity.blockPos is None:
                    continue
                comp = entity.getComponent(Rules.COMPONENT)
                state = (comp.face, comp.facing, bool(comp.locked), comp.freqFirst, comp.freqLast)
                if self._shown.get(entity.id) != state:
                    self._rebuild(entity, state)

        def _rebuild(self, entity, state):
            self._clear(entity.id)
            self._shown[entity.id] = state
            face, facing, locked = state[0], state[1], state[2]
            if _orientation(face, facing) is None:
                return
            drops = []
            for first, raw in ((True, state[3]), (False, state[4])):
                item = deserializeItemDict(raw) if raw else None
                dropId = _spawn(entity, face, facing, first, locked, item) if item else None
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


def _handleSettled(pos):
    value = _blockInfo.GetBlockEntityMolangValue(pos, HANDLE_SET)
    return value is not None and abs(float(value) - 1.0) < 1e-4


def _registerHandleSystem():
    @registerSystem("ClientWorld", priority=SYSTEM_PRIORITY + 1)
    class CreateConnectedLinkedAnalogLeverHandleSystem(System):
        requiredComponents = [ANALOG_COMPONENT, Rules.COMPONENT]

        def __init__(self, world):
            super(CreateConnectedLinkedAnalogLeverHandleSystem, self).__init__(world)
            self._pushed = {}
            self._tick = 0

        def onEntityRemoved(self, entity):
            self._pushed.pop(entity.id, None)
            super(CreateConnectedLinkedAnalogLeverHandleSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            self._pushed.pop(entity.id, None)
            super(CreateConnectedLinkedAnalogLeverHandleSystem, self).onEntitySilentRemoved(entity)

        def onDimensionChanged(self, toDimensionId):
            self._pushed.clear()

        def update(self, dt=0):
            self._tick += 1
            recheck = self._tick % HANDLE_RECHECK == 0
            for entity in list(self._matchedEntities):
                if not entity.active or entity.blockPos is None:
                    continue
                link = entity.getComponent(Rules.COMPONENT)
                if _orientation(link.face, link.facing) is None:
                    continue
                key = (link.face, link.facing, int(entity.getComponent(ANALOG_COMPONENT).state))
                pos = tuple(int(v) for v in entity.blockPos)
                if self._pushed.get(entity.id) == key and (not recheck or _handleSettled(pos)):
                    continue
                for name, value in molangValues(key[0], key[1], key[2]):
                    _blockInfo.SetBlockEntityMolangValue(pos, name, value)
                if _handleSettled(pos):
                    self._pushed[entity.id] = key
                else:
                    self._pushed.pop(entity.id, None)


def _slotOffset(first):
    def offset(view, side):
        orientation = viewOrientation(view)
        if orientation is None or view.value(Rules.COMPONENT, "locked", False):
            return None
        if side != Rules.plateSide(*orientation):
            return None
        return Rules.slotCenter(orientation[0], orientation[1], first, False)

    return offset


def _slotHit(first):
    wanted = Rules.FIRST if first else Rules.SECOND

    def testHit(view, side, hit):
        orientation = viewOrientation(view)
        return orientation is not None and Rules.clickTarget(view.name, orientation[0], orientation[1], hit,
                                                             dualHit or None) == wanted

    return testHit


def _hasFrequency(first):
    def hasFilter(view, side):
        return bool(view.value(Rules.COMPONENT, _field(first), ""))

    return hasFilter


def _tip(first):
    def tip(view, side):
        filled = bool(view.value(Rules.COMPONENT, _field(first), ""))
        return [FIRST_TITLE if first else SECOND_TITLE, TIP_REPLACE if filled else TIP_SET]

    return tip


def _registerValueBoxes(ext):
    if not ext.hasCapability("value_box_registration"):
        return
    boxes = ext.valueBoxes
    slots = []
    for first, key in ((True, "first"), (False, "second")):
        extra = {"tip": _tip(first)} if ext.hasCapability("value_box_tips") else {}
        if ext.hasCapability("value_box_test_hit"):
            extra.update(testHit=_slotHit(first), whileSneaking=True)
        slots.append(boxes.box(key, boxes.FILTER, offset=_slotOffset(first), hasFilter=_hasFrequency(first),
                               scale=Rules.SLOT_SCALE, **extra))
    result = boxes.register(list(Rules.BLOCKS), slots)
    if not (result or {}).get("ok"):
        diagnostic("linked transmitter frequency slots not registered: %s" % (result or {}).get("error"))


def _localHit(blockPos):
    pick = clickPick()
    if pick.get("type") != "Block" or (pick.get("x"), pick.get("y"), pick.get("z")) != blockPos:
        return None
    hit = [pick.get(key) for key in ("hitPosX", "hitPosY", "hitPosZ")]
    return None if None in hit else tuple(hit[axis] - blockPos[axis] for axis in range(3))


def _passes(entity, localHit, sneaking, itemName):
    comp = entity.getComponent(Rules.COMPONENT) if entity is not None else None
    if comp is None or localHit is None or _orientation(comp.face, comp.facing) is None:
        return False
    target = Rules.clickTarget(entity.blockName, comp.face, comp.facing, localHit, dualHit or None, isTapPick())
    return Rules.passesToItem(target, bool(comp.locked), sneaking, itemName)


def _passesToItem(itemName, sneaking, hit):
    blockPos = tuple(int(v) for v in hit[0])
    entity = ClientWorld().getEntityByPos(blockPos, compFactory.CreateGame(levelId).GetCurrentDimension())
    return _passes(entity, _localHit(blockPos), sneaking, itemName)


def _usesUp(click):
    return not _passes(click.entity(), click.hit, click.sneaking, click.itemName)


def registerLinkedTransmittersClient(ctx):
    registerBlocks(ctx.ext)
    if ctx.hasCapability("pick_boxes"):
        registerPickBoxes()
    for block in Rules.BLOCKS:
        frequencyHolders.register(block)
        registerItemPass(block, _passesToItem)
    _registerValueBoxes(ctx.ext)
    _registerSystem()
    _registerHandleSystem()


def registerConsumedUseClient(_ctx):
    registerConsumedUse(Rules.BLOCKS, _usesUp, early=True)
