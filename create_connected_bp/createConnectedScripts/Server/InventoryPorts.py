# -*- coding: utf-8 -*-

from ..CreateSDK.DirectedPlacement import _playWrenchRotateSound, placementStates
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Faces import directedWrench, neighbor, opposite, targetDirection
from ..CreateSDK.Funnels import FunnelContainerHandler
from ..CreateSDK.Inventory import HopperIOHelper, isContainer
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerBoilers import isIrrelevantNeighborChange
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import DeployerLook, InventoryPorts
from ..Shared.InventoryPortsEcs import registerBlocks
from . import ContainerForwarding
from .EventListen import listenServerEvent
from .SignalWatch import received, recheck, watchComponent

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 520
STOCKPILE_SWITCH = "create:stockpile_switch"
REFRESH_TRIES = 20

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


def targetOf(pos, dimensionId):
    entity = ServerWorld().getEntityByPos(tuple(pos), dimensionId)
    comp = entity.getComponent(InventoryPorts.COMPONENT) if entity else None
    if comp is None or not comp.attached or comp.targetFace < 0:
        return None
    face = InventoryPorts.FACE_NAMES[comp.targetFace]
    return neighbor(tuple(pos), face), InventoryPorts.FACE_NAMES.index(opposite(face))


def refresh(entity, powered=None):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    comp = entity.getComponent(InventoryPorts.COMPONENT)
    if powered is None:
        powered = received(entity, comp.powered)
    if powered is None:
        return False
    states = _blockStates(pos, dimensionId)
    target, facing = states.get(InventoryPorts.TARGET_STATE), states.get(InventoryPorts.FACING_STATE)
    if not target or not facing:
        return True
    face = targetDirection(target, facing)
    targetPos = neighbor(pos, face)
    attached = InventoryPorts.isAttached(powered, isContainer(targetPos, dimensionId),
                                         _blockNameAt(targetPos, dimensionId))
    if comp.powered != powered:
        comp.powered = powered
    comp.attached = attached
    comp.targetFace = InventoryPorts.FACE_NAMES.index(face)
    if bool(states.get(InventoryPorts.ATTACHED_STATE)) != attached:
        _setStates(pos, dimensionId, states, {InventoryPorts.ATTACHED_STATE: attached})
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


def wrenchPort(entity, clickedFace):
    if clickedFace not in range(6):
        return
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    states = _blockStates(pos, dimensionId)
    target, facing = states.get(InventoryPorts.TARGET_STATE), states.get(InventoryPorts.FACING_STATE)
    if not target or not facing:
        return
    newTarget, newFacing = directedWrench(target, facing, InventoryPorts.FACE_NAMES[clickedFace])
    if (newTarget, newFacing) == (target, facing):
        return
    _setStates(pos, dimensionId, states, {InventoryPorts.TARGET_STATE: newTarget,
                                          InventoryPorts.FACING_STATE: newFacing})
    _playWrenchRotateSound(pos, dimensionId=dimensionId)
    _schedule(entity)


class CreateConnectedInventoryPortPlacement(PlacementRules):
    BLOCK_ID = InventoryPorts.PORT

    def onPlace(self, args):
        dimensionId = args.get("dimensionId", 0)
        pos = (args["x"], args["y"], args["z"])
        states = placementStates(STOCKPILE_SWITCH, pos, args.get("entityId"), lambda p: isContainer(p, dimensionId),
                                 args.get("face"), dimensionId)
        if not states:
            return
        aux = getAuxFromBlockStates(InventoryPorts.PORT, {
            InventoryPorts.TARGET_STATE: states[InventoryPorts.TARGET_STATE],
            InventoryPorts.FACING_STATE: states[InventoryPorts.FACING_STATE],
            InventoryPorts.ATTACHED_STATE: False,
        })
        if aux is not None:
            args["auxData"] = aux


def _onDeployed(ctx):
    pos, dimensionId = tuple(ctx.pos), ctx.dimensionId
    states, entity = _blockStates(pos, dimensionId), ServerWorld().getEntityByPos(pos, dimensionId)
    if not states or entity is None:
        return
    toward = InventoryPorts.FACE_NAMES[ctx.face ^ 1]
    target, facing = InventoryPorts.placedPortStates(
        DeployerLook.nearestDirections(toward), DeployerLook.horizontalDirection(toward),
        lambda face: isContainer(neighbor(pos, face), dimensionId))
    _setStates(pos, dimensionId, states, {InventoryPorts.TARGET_STATE: target, InventoryPorts.FACING_STATE: facing})
    _schedule(entity)


class CreateConnectedInventoryPortHandler(FunnelContainerHandler):

    acceptsPredicate = True
    describesMovingCells = True

    def isContainer(self, containerPos, dimensionId, itemComp):
        return True

    def insertItem(self, containerPos, dimensionId, itemDict, itemComp, simulate=False, fromDirection=None):
        target = targetOf(containerPos, dimensionId)
        if target is None:
            return 0
        return ContainerForwarding.insert(containerPos, dimensionId, target, itemDict, simulate)

    def simulateInsertAll(self, containerPos, dimensionId, items, itemComp, fromDirection=None):
        target = targetOf(containerPos, dimensionId)
        return ContainerForwarding.leftover(containerPos, dimensionId, target, items) if target else items

    def extractItem(self, containerPos, dimensionId, itemComp, amount=1, simulate=False, predicate=None,
                    exactly=False):
        target = targetOf(containerPos, dimensionId)
        if target is None:
            return {}
        return ContainerForwarding.extract(containerPos, dimensionId, target, itemComp, amount, simulate, predicate,
                                           exactly)

    def getContainerSize(self, containerPos, dimensionId, itemComp):
        target = targetOf(containerPos, dimensionId)
        return ContainerForwarding.size(containerPos, dimensionId, target) if target else 0

    def getAllSlots(self, containerPos, dimensionId, itemComp):
        target = targetOf(containerPos, dimensionId)
        return ContainerForwarding.slots(containerPos, dimensionId, target) if target else []

    def extractFromSlot(self, containerPos, dimensionId, itemComp, slot, amount, simulate=False):
        target = targetOf(containerPos, dimensionId)
        if target is None:
            return 0
        return ContainerForwarding.takeFromSlot(containerPos, dimensionId, target, slot, amount, simulate)

    def describeTransactionEndpoints(self, containerPos, dimensionId, transactions, moving=None):
        target = targetOf(containerPos, dimensionId)
        return ContainerForwarding.endpoints(containerPos, dimensionId, target, moving) if target else []

    def forwardedTargets(self, containerPos, dimensionId):
        target = targetOf(containerPos, dimensionId)
        return [target[0]] if target else []


_handler = CreateConnectedInventoryPortHandler()


def _hopperInsert(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    return lambda itemDict, simulate=False: _handler.insertItem(pos, dimensionId, itemDict, None, simulate)


def _hopperExtract(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    itemComp = compFactory.CreateItem(levelId)
    return lambda amount, simulate=False: _handler.extractItem(pos, dimensionId, itemComp, amount, simulate) or None


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedInventoryPortSystem(System):
        requiredComponents = [InventoryPorts.COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateConnectedInventoryPortSystem, self).onEntityAdded(entity)
            _schedule(entity)
            _pending[entity.id] = (entity, REFRESH_TRIES)
            recheck(entity)

        def onEntityRemoved(self, entity):
            _forget(entity)
            super(CreateConnectedInventoryPortSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _forget(entity)
            super(CreateConnectedInventoryPortSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            if _pending:
                _retryPending()
            for entity in list(self._matchedEntities):
                pos = tuple(entity.blockPos)
                if entity.active and _hoppers.hasNeighbors(pos):
                    _hoppers.tick(pos, entity.dimensionId, _hopperInsert(entity), _hopperExtract(entity))


def _forget(entity):
    _pending.pop(entity.id, None)
    _hoppers.clearCache(tuple(entity.blockPos))


def _onNeighborChanged(args):
    if args.get("blockName") != InventoryPorts.PORT or isIrrelevantNeighborChange(args):
        return
    entity = ServerWorld().getEntityByPos((args["posX"], args["posY"], args["posZ"]), args["dimensionId"])
    if entity is not None:
        _pending[entity.id] = (entity, REFRESH_TRIES)


def registerInventoryPorts(ctx):
    registerBlocks(ctx.ext)
    result = ctx.ext.registerFunnelContainer(InventoryPorts.PORT, _handler, "self")
    if not (result or {}).get("ok"):
        diagnostic("inventory access port not registered as funnel container: %s" % (result or {}).get("error"))
    if ctx.hasCapability("deployer_placed_block"):
        ctx.ext.deployers.registerPlacedBlock(InventoryPorts.PORT, _onDeployed)
    _registerSystem()
    watchComponent(InventoryPorts.PORT, InventoryPorts.COMPONENT, _setPowered)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
