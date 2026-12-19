# -*- coding: utf-8 -*-

from ..CreateSDK.DirectedPlacement import _playWrenchRotateSound, placementStates
from ..CreateSDK.Ecs import Behaviour, System, registerSystem
from ..CreateSDK.Faces import neighbor, opposite, targetDirection
from ..CreateSDK.FilterSlots import physicalFilterOf
from ..CreateSDK.Funnels import FunnelContainerHandler
from ..CreateSDK.Inventory import HopperIOHelper, isContainer
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.RemovalGuards import isGuardedRemoval, isSourceSnapshotLocked
from ..CreateSDK.ServerBoilers import isIrrelevantNeighborChange
from ..CreateSDK.ServerFilterSlots import applyFilterSlot
from ..CreateSDK.ServerInteractions import onBlock
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import InventoryPorts, InventoryPortsEcs
from ..Shared.InventoryPortsEcs import (CreateConnectedBridgeNegativeFilter, CreateConnectedBridgePositiveFilter,
                                        registerBridgeBlocks)
from . import ContainerForwarding
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 521
STOCKPILE_SWITCH = "create:stockpile_switch"
REFRESH_TRIES = 20
SLOT_OFFSET = 100000

_hoppers = HopperIOHelper()
_pending = {}


def _blockStates(pos, dimensionId):
    return compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId) or {}


def _blockNameAt(pos, dimensionId):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name", "")


def _setStates(pos, dimensionId, states, changes):
    newStates = dict(states)
    newStates.update(changes)
    compFactory.CreateBlockState(levelId).SetBlockStates(pos, newStates, dimensionId)


def _target(pos, face):
    return neighbor(pos, face), InventoryPorts.FACE_NAMES.index(opposite(face))


def endsOf(pos, dimensionId):
    pos = tuple(pos)
    entity = ServerWorld().getEntityByPos(pos, dimensionId)
    comp = entity.getComponent(InventoryPorts.BRIDGE_COMPONENT) if entity else None
    if comp is None or comp.axis not in InventoryPorts.AXES:
        return None
    negativeFace, positiveFace = InventoryPorts.axisEnds(comp.axis)
    return (entity, _target(pos, negativeFace) if comp.attachedNegative else None,
            _target(pos, positiveFace) if comp.attachedPositive else None)


def _filters(entity):
    return (Behaviour.getFromEntity(entity, CreateConnectedBridgeNegativeFilter),
            Behaviour.getFromEntity(entity, CreateConnectedBridgePositiveFilter))


def _passes(behaviour, itemDict):
    if behaviour is None:
        return True, True
    return (behaviour.test(itemDict.get("newItemName", ""), itemDict.get("newAuxValue", 0), itemDict.get("userData")),
            not behaviour.hasFilter())


def _attachedAt(targetPos, dimensionId, powered):
    return InventoryPorts.isAttached(powered, isContainer(targetPos, dimensionId), _blockNameAt(targetPos, dimensionId))


def refresh(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    strength = compFactory.CreateRedStone(levelId).GetStrength(pos, dimensionId)
    if strength is None or strength < 0:
        return False
    states = _blockStates(pos, dimensionId)
    axis = states.get(InventoryPorts.AXIS_STATE)
    if axis not in InventoryPorts.AXES:
        return True
    powered = strength > 0
    negativeFace, positiveFace = InventoryPorts.axisEnds(axis)
    attachedNegative = _attachedAt(neighbor(pos, negativeFace), dimensionId, powered)
    attachedPositive = _attachedAt(neighbor(pos, positiveFace), dimensionId, powered)
    comp = entity.getComponent(InventoryPorts.BRIDGE_COMPONENT)
    if comp.powered != powered:
        comp.powered = powered
    if comp.axis != axis:
        comp.axis = axis
    comp.attachedNegative, comp.attachedPositive = attachedNegative, attachedPositive
    changes = {}
    for state, value in ((InventoryPorts.ATTACHED_NEGATIVE_STATE, attachedNegative),
                         (InventoryPorts.ATTACHED_POSITIVE_STATE, attachedPositive)):
        if bool(states.get(state)) != value:
            changes[state] = value
    if changes:
        _setStates(pos, dimensionId, states, changes)
    _hoppers.scanNeighbors(pos, dimensionId)
    return True


def _schedule(entity):
    if not refresh(entity):
        _pending[entity.id] = (entity, REFRESH_TRIES)


def _retryPending():
    for entityId, (entity, tries) in list(_pending.items()):
        if not entity.active or refresh(entity) or tries <= 1:
            _pending.pop(entityId, None)
        else:
            _pending[entityId] = (entity, tries - 1)


def wrenchBridge(entity, clickedFace):
    if clickedFace not in range(6):
        return
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    states = _blockStates(pos, dimensionId)
    axis = states.get(InventoryPorts.AXIS_STATE)
    if axis not in InventoryPorts.AXES:
        return
    newAxis = InventoryPorts.rotatedAxis(axis, InventoryPorts.FACE_NAMES[clickedFace])
    if newAxis == axis:
        return
    _setStates(pos, dimensionId, states, {InventoryPorts.AXIS_STATE: newAxis})
    _playWrenchRotateSound(pos, dimensionId=dimensionId)
    _schedule(entity)


class CreateConnectedInventoryBridgePlacement(PlacementRules):
    BLOCK_ID = InventoryPorts.BRIDGE

    def onPlace(self, args):
        dimensionId = args.get("dimensionId", 0)
        pos = (args["x"], args["y"], args["z"])
        states = placementStates(STOCKPILE_SWITCH, pos, args.get("entityId"), lambda p: isContainer(p, dimensionId),
                                 args.get("face"), dimensionId)
        if not states:
            return
        face = targetDirection(states[InventoryPorts.TARGET_STATE], states[InventoryPorts.FACING_STATE])
        aux = getAuxFromBlockStates(InventoryPorts.BRIDGE, {
            InventoryPorts.AXIS_STATE: InventoryPorts.axisOfFace(face),
            InventoryPorts.ATTACHED_NEGATIVE_STATE: False,
            InventoryPorts.ATTACHED_POSITIVE_STATE: False,
        })
        if aux is not None:
            args["auxData"] = aux


class CreateConnectedInventoryBridgeHandler(FunnelContainerHandler):

    acceptsPredicate = True

    def isContainer(self, containerPos, dimensionId, itemComp):
        return True

    def insertItem(self, containerPos, dimensionId, itemDict, itemComp, simulate=False, fromDirection=None):
        ends = endsOf(containerPos, dimensionId)
        if ends is None or (ends[1] is None and ends[2] is None):
            return 0
        entity, negativeTarget, positiveTarget = ends
        negativeFilter, positiveFilter = _filters(entity)
        negativePass, negativeEmpty = _passes(negativeFilter, itemDict)
        positivePass, positiveEmpty = _passes(positiveFilter, itemDict)
        total, inserted = itemDict.get("count", 0), 0
        if negativeTarget and InventoryPorts.bridgeAccepts(negativePass, positivePass, negativeEmpty, positiveEmpty):
            inserted = ContainerForwarding.insert(containerPos, dimensionId, negativeTarget, itemDict, simulate)
        if (positiveTarget and inserted < total
                and InventoryPorts.bridgeAccepts(positivePass, negativePass, positiveEmpty, negativeEmpty)):
            rest = dict(itemDict)
            rest["count"] = total - inserted
            inserted += ContainerForwarding.insert(containerPos, dimensionId, positiveTarget, rest, simulate)
        return inserted

    def extractItem(self, containerPos, dimensionId, itemComp, amount=1, simulate=False, predicate=None,
                    exactly=False):
        ends = endsOf(containerPos, dimensionId)
        for target in (ends[1:] if ends else ()):
            if target is None:
                continue
            result = ContainerForwarding.extract(containerPos, dimensionId, target, itemComp, amount, simulate,
                                                 predicate, exactly)
            if result:
                return result
        return {}

    def getContainerSize(self, containerPos, dimensionId, itemComp):
        ends = endsOf(containerPos, dimensionId)
        return sum(ContainerForwarding.size(containerPos, dimensionId, target)
                   for target in (ends[1:] if ends else ()) if target is not None)

    def getAllSlots(self, containerPos, dimensionId, itemComp):
        ends = endsOf(containerPos, dimensionId)
        out = []
        for offset, target in zip((0, SLOT_OFFSET), ends[1:] if ends else ()):
            if target is not None:
                out.extend((slot + offset, item) for slot, item in ContainerForwarding.slots(containerPos, dimensionId,
                                                                                            target))
        return out

    def extractFromSlot(self, containerPos, dimensionId, itemComp, slot, amount, simulate=False):
        ends = endsOf(containerPos, dimensionId)
        if ends is None:
            return 0
        target, slot = (ends[2], slot - SLOT_OFFSET) if slot >= SLOT_OFFSET else (ends[1], slot)
        if target is None:
            return 0
        return ContainerForwarding.takeFromSlot(containerPos, dimensionId, target, slot, amount, simulate)

    def describeTransactionEndpoints(self, containerPos, dimensionId, transactions):
        ends = endsOf(containerPos, dimensionId)
        out = []
        for target in (ends[1:] if ends else ()):
            if target is None:
                continue
            endpoints = ContainerForwarding.endpoints(containerPos, dimensionId, target)
            if endpoints is None:
                return None
            out.extend(endpoints)
        return out

    def forwardedTargets(self, containerPos, dimensionId):
        ends = endsOf(containerPos, dimensionId)
        return [target[0] for target in (ends[1:] if ends else ()) if target is not None]


_handler = CreateConnectedInventoryBridgeHandler()


def _onBridgeUse(ctx):
    if ctx.sneaking or ctx.handItemName == "create:wrench":
        return None
    entity = ServerWorld().getEntityByPos(tuple(int(v) for v in ctx.blockPos), ctx.dimensionId)
    comp = entity.getComponent(InventoryPorts.BRIDGE_COMPONENT) if entity else None
    if comp is None or comp.axis not in InventoryPorts.AXES:
        return None
    side = InventoryPorts.bridgeSlotHit(comp.axis, (ctx.clickX, ctx.clickY, ctx.clickZ))
    if side is None:
        return None
    negativeFilter, positiveFilter = _filters(entity)
    behaviour = negativeFilter if side == InventoryPorts.axisEnds(comp.axis)[0] else positiveFilter
    if behaviour is None:
        return None
    applyFilterSlot(ctx, behaviour)
    ServerWorld().persistEntity(entity, onlyDirty=True)
    return True


def _dropFilter(behaviour):
    entity = behaviour.entity
    if entity is None or entity.blockPos is None:
        return
    pos, dimensionId = tuple(int(v) for v in entity.blockPos), entity.dimensionId
    if isGuardedRemoval(pos, dimensionId) or isSourceSnapshotLocked(pos, dimensionId):
        return
    dropped = physicalFilterOf(behaviour.filterStack, behaviour.filterItem, behaviour.filterCustomData)
    if dropped is not None:
        compFactory.CreateItem(levelId).SpawnItemToLevel(dropped, dimensionId, (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5))


def _hopperInsert(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    return lambda itemDict, simulate=False: _handler.insertItem(pos, dimensionId, itemDict, None, simulate)


def _hopperExtract(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    itemComp = compFactory.CreateItem(levelId)
    return lambda amount, simulate=False: _handler.extractItem(pos, dimensionId, itemComp, amount, simulate) or None


def _forget(entity):
    _pending.pop(entity.id, None)
    _hoppers.clearCache(tuple(entity.blockPos))


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedInventoryBridgeSystem(System):
        requiredComponents = [InventoryPorts.BRIDGE_COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateConnectedInventoryBridgeSystem, self).onEntityAdded(entity)
            _schedule(entity)

        def onEntityRemoved(self, entity):
            _forget(entity)
            super(CreateConnectedInventoryBridgeSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _forget(entity)
            super(CreateConnectedInventoryBridgeSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            if _pending:
                _retryPending()
            for entity in list(self._matchedEntities):
                pos = tuple(entity.blockPos)
                if entity.active and _hoppers.hasNeighbors(pos):
                    _hoppers.tick(pos, entity.dimensionId, _hopperInsert(entity), _hopperExtract(entity))


def _bridgeAt(args):
    if args.get("blockName") != InventoryPorts.BRIDGE:
        return None
    return ServerWorld().getEntityByPos((args["posX"], args["posY"], args["posZ"]), args["dimensionId"])


def _onNeighborChanged(args):
    entity = _bridgeAt(args)
    if entity is not None and not isIrrelevantNeighborChange(args):
        _pending[entity.id] = (entity, REFRESH_TRIES)


def _onStrengthChanged(args):
    entity = _bridgeAt(args)
    if entity is not None:
        _schedule(entity)


def registerInventoryBridges(ctx):
    registerBridgeBlocks(ctx.ext)
    InventoryPortsEcs.onFilterDestroyed = _dropFilter
    result = ctx.ext.registerFunnelContainer(InventoryPorts.BRIDGE, _handler, "self")
    if not (result or {}).get("ok"):
        diagnostic("inventory bridge not registered as funnel container: %s" % (result or {}).get("error"))
    onBlock(InventoryPorts.BRIDGE, filterSlot=True)(_onBridgeUse)
    _registerSystem()
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    listenServerEvent("BlockStrengthChangedServerEvent", _onStrengthChanged)
