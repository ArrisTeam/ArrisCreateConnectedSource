# -*- coding: utf-8 -*-

from ..CreateSDK.BuildPermission import mayBuild
from ..CreateSDK.DirectedPlacement import _playWrenchRotateSound, placementStates
from ..CreateSDK.Ecs import Behaviour, System, registerSystem
from ..CreateSDK.Faces import neighbor, opposite, targetDirection
from ..CreateSDK.FilterSlots import physicalFilterOf
from ..CreateSDK.Funnels import FunnelContainerHandler
from ..CreateSDK.Inventory import HopperIOHelper, isContainer
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.RemovalGuards import isGuardedRemoval, isSourceSnapshotLocked
from ..CreateSDK.ServerBoilers import isIrrelevantNeighborChange
from ..CreateSDK.ServerConsumedUse import register as registerConsumedUse
from ..CreateSDK.ServerFilterSlots import applyFilterSlot
from ..CreateSDK.ServerInteractions import onBlock
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import DeployerLook, InventoryPorts, InventoryPortsEcs
from ..Shared.InventoryPortsEcs import (CreateConnectedBridgeNegativeFilter, CreateConnectedBridgePositiveFilter,
                                        registerBridgeBlocks)
from . import ContainerForwarding
from .EventListen import listenServerEvent
from .SignalWatch import received, recheck, watchComponent

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 521
SLOT_PRIORITY = 62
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


def _accepting(ends, itemDict):
    entity, negativeTarget, positiveTarget = ends
    negativeFilter, positiveFilter = _filters(entity)
    negativePass, negativeEmpty = _passes(negativeFilter, itemDict)
    positivePass, positiveEmpty = _passes(positiveFilter, itemDict)
    out = []
    if negativeTarget and InventoryPorts.bridgeAccepts(negativePass, positivePass, negativeEmpty, positiveEmpty):
        out.append(negativeTarget)
    if positiveTarget and InventoryPorts.bridgeAccepts(positivePass, negativePass, positiveEmpty, negativeEmpty):
        out.append(positiveTarget)
    return out


def _targets(pos, dimensionId):
    ends = endsOf(pos, dimensionId)
    return [target for target in (ends[1:] if ends else ()) if target is not None]


def _positiveOffset(ends, pos, dimensionId):
    return (ContainerForwarding.size(pos, dimensionId, ends[1]) or SLOT_OFFSET) if ends[1] is not None else 0


def _takeOneKind(pos, dimensionId, targets, itemComp, amount, simulate, predicate):
    taken, left = [], amount
    for target in targets:
        wanted = predicate if not taken else (lambda item, kind=taken[0][1]: InventoryPorts.sameKind(item, kind))
        got = ContainerForwarding.extract(pos, dimensionId, target, itemComp, left, simulate, wanted)
        if got:
            taken.append((target, got))
            left -= got["count"]
        if left <= 0:
            break
    return taken


def _enoughKind(pos, dimensionId, targets, itemComp, amount, predicate):
    short = []
    while True:
        def wanted(item, skipped=tuple(short)):
            return (predicate is None or predicate(item)) and not any(InventoryPorts.sameKind(item, kind) for kind in skipped)

        taken = _takeOneKind(pos, dimensionId, targets, itemComp, amount, True, wanted)
        if not taken:
            return None
        if sum(got["count"] for _target, got in taken) >= amount:
            return taken[0][1]
        short.append(taken[0][1])


def _movingParts(pos, dimensionId, moving):
    parts = []
    if "insert" in moving:
        item = dict(moving["insert"])
        ends = endsOf(pos, dimensionId)
        for target in _accepting(ends, item) if ends else ():
            moved = ContainerForwarding.insert(pos, dimensionId, target, item, True)
            if moved > 0:
                parts.append((target, {"insert": dict(item, count=moved)}))
                item["count"] -= moved
            if item["count"] <= 0:
                break
        return parts
    amount, predicate = moving["extract"]
    for target, got in _takeOneKind(pos, dimensionId, _targets(pos, dimensionId), compFactory.CreateItem(levelId), amount, True,
                                    predicate):
        parts.append((target, {"extract": (got["count"], lambda item, kind=got: InventoryPorts.sameKind(item, kind))}))
    return parts


def _attachedAt(targetPos, dimensionId, powered):
    return InventoryPorts.isAttached(powered, isContainer(targetPos, dimensionId), _blockNameAt(targetPos, dimensionId))


def refresh(entity, powered=None):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    comp = entity.getComponent(InventoryPorts.BRIDGE_COMPONENT)
    if powered is None:
        powered = received(entity, comp.powered)
    if powered is None:
        return False
    states = _blockStates(pos, dimensionId)
    axis = states.get(InventoryPorts.AXIS_STATE)
    if axis not in InventoryPorts.AXES:
        return True
    negativeFace, positiveFace = InventoryPorts.axisEnds(axis)
    attachedNegative = _attachedAt(neighbor(pos, negativeFace), dimensionId, powered)
    attachedPositive = _attachedAt(neighbor(pos, positiveFace), dimensionId, powered)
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


def _setPowered(pos, dimensionId, powered):
    refresh(ServerWorld().getEntityByPos(pos, dimensionId), powered)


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


def _onDeployed(ctx):
    pos, dimensionId = tuple(ctx.pos), ctx.dimensionId
    states, entity = _blockStates(pos, dimensionId), ServerWorld().getEntityByPos(pos, dimensionId)
    if not states or entity is None:
        return
    axis = InventoryPorts.placedAxis(DeployerLook.nearestDirections(InventoryPorts.FACE_NAMES[ctx.face ^ 1]),
                                     lambda face: isContainer(neighbor(pos, face), dimensionId))
    _setStates(pos, dimensionId, states, {InventoryPorts.AXIS_STATE: axis})
    _schedule(entity)


class CreateConnectedInventoryBridgeHandler(FunnelContainerHandler):

    acceptsPredicate = True
    describesMovingCells = True

    def isContainer(self, containerPos, dimensionId, itemComp):
        return True

    def insertItem(self, containerPos, dimensionId, itemDict, itemComp, simulate=False, fromDirection=None):
        ends = endsOf(containerPos, dimensionId)
        total, inserted = itemDict.get("count", 0), 0
        for target in _accepting(ends, itemDict) if ends else ():
            if inserted < total:
                inserted += ContainerForwarding.insert(containerPos, dimensionId, target, dict(itemDict, count=total - inserted), simulate)
        return inserted

    def simulateInsertAll(self, containerPos, dimensionId, items, itemComp, fromDirection=None):
        ends = endsOf(containerPos, dimensionId)
        for end in (ends[1:] if ends else ()):
            if end is not None:
                accepted = [end in _accepting(ends, item) for item in items]
                mine = [item for item, taken in zip(items, accepted) if taken]
                rest = [item for item, taken in zip(items, accepted) if not taken]
                items = rest + ContainerForwarding.leftover(containerPos, dimensionId, end, mine)
        return items

    def extractItem(self, containerPos, dimensionId, itemComp, amount=1, simulate=False, predicate=None,
                    exactly=False):
        targets = _targets(containerPos, dimensionId)
        if len(targets) == 1:
            return ContainerForwarding.extract(containerPos, dimensionId, targets[0], itemComp, amount, simulate, predicate, exactly)
        wanted = predicate
        if exactly and targets:
            kind = _enoughKind(containerPos, dimensionId, targets, itemComp, amount, predicate)
            if kind is None:
                return {}
            if simulate:
                return dict(kind, count=amount)
            wanted = lambda item: InventoryPorts.sameKind(item, kind)
        taken = _takeOneKind(containerPos, dimensionId, targets, itemComp, amount, simulate, wanted)
        return dict(taken[0][1], count=sum(got["count"] for _target, got in taken)) if taken else {}

    def getContainerSize(self, containerPos, dimensionId, itemComp):
        return sum(ContainerForwarding.size(containerPos, dimensionId, target) for target in _targets(containerPos, dimensionId))

    def getAllSlots(self, containerPos, dimensionId, itemComp):
        ends = endsOf(containerPos, dimensionId)
        if ends is None:
            return []
        out = []
        for offset, target in zip((0, _positiveOffset(ends, containerPos, dimensionId)), ends[1:]):
            if target is not None:
                out.extend((slot + offset, item) for slot, item in ContainerForwarding.slots(containerPos, dimensionId,
                                                                                            target))
        return out

    def extractFromSlot(self, containerPos, dimensionId, itemComp, slot, amount, simulate=False):
        ends = endsOf(containerPos, dimensionId)
        if ends is None:
            return 0
        offset = _positiveOffset(ends, containerPos, dimensionId)
        target, slot = (ends[2], slot - offset) if slot >= offset else (ends[1], slot)
        if target is None:
            return 0
        return ContainerForwarding.takeFromSlot(containerPos, dimensionId, target, slot, amount, simulate)

    def describeTransactionEndpoints(self, containerPos, dimensionId, transactions, moving=None):
        parts = [(target, moving) for target in _targets(containerPos, dimensionId)]
        if moving is not None and any(ContainerForwarding.isRegistered(target, dimensionId) for target, _moving in parts):
            parts = _movingParts(containerPos, dimensionId, moving)
        out = []
        for target, part in parts:
            endpoints = ContainerForwarding.endpoints(containerPos, dimensionId, target, part)
            if endpoints is None:
                return None
            out.extend(endpoints)
        return out

    def forwardedTargets(self, containerPos, dimensionId):
        return [target[0] for target in _targets(containerPos, dimensionId)]


_handler = CreateConnectedInventoryBridgeHandler()


def _onBridgeUse(ctx):
    if ctx.sneaking or ctx.handItemName == InventoryPorts.CLIPBOARD or not mayBuild(serverApi, ctx.playerId):
        return None
    entity = ServerWorld().getEntityByPos(tuple(int(v) for v in ctx.blockPos), ctx.dimensionId)
    comp = entity.getComponent(InventoryPorts.BRIDGE_COMPONENT) if entity else None
    if comp is None or comp.axis not in InventoryPorts.AXES:
        return None
    side = InventoryPorts.bridgeSlotHit(comp.axis, (ctx.clickX, ctx.clickY, ctx.clickZ))
    if side is None:
        return None
    if ctx.handItemName in InventoryPorts.NOT_FILTERS:
        return True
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
            _pending[entity.id] = (entity, REFRESH_TRIES)
            recheck(entity)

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


def _onNeighborChanged(args):
    if args.get("blockName") != InventoryPorts.BRIDGE or isIrrelevantNeighborChange(args):
        return
    entity = ServerWorld().getEntityByPos((args["posX"], args["posY"], args["posZ"]), args["dimensionId"])
    if entity is not None:
        _pending[entity.id] = (entity, REFRESH_TRIES)


def registerInventoryBridges(ctx):
    registerBridgeBlocks(ctx.ext)
    InventoryPortsEcs.onFilterDestroyed = _dropFilter
    result = ctx.ext.registerFunnelContainer(InventoryPorts.BRIDGE, _handler, "self")
    if not (result or {}).get("ok"):
        diagnostic("inventory bridge not registered as funnel container: %s" % (result or {}).get("error"))
    onBlock(InventoryPorts.BRIDGE, priority=SLOT_PRIORITY, filterSlot=True)(_onBridgeUse)
    if ctx.hasCapability("deployer_placed_block"):
        ctx.ext.deployers.registerPlacedBlock(InventoryPorts.BRIDGE, _onDeployed)
    _registerSystem()
    watchComponent(InventoryPorts.BRIDGE, InventoryPorts.BRIDGE_COMPONENT, _setPowered)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)


def registerConsumedUseServer(_ctx):
    registerConsumedUse(InventoryPorts.BRIDGE)
