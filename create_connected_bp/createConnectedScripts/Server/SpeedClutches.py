# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.KineticPlacement import (_getNearestLookingDirection, _getPreferredFacing, facingToAux,
                                          isPlayerSneaking)
from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules
from ..CreateSDK.ServerRedstone import getBlockStates
from ..CreateSDK.SplitShafts import server as splitShafts
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import SpeedClutches
from ..Shared.SpeedClutchesEcs import facingOf, registerBlocks, registerValueBoxes
from . import NetworkPresence

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 5
SETTLE_TICKS = 2


def _place(name, args):
    preferred = _getPreferredFacing((args["x"], args["y"], args["z"]), args["dimensionId"],
                                    compFactory.CreateBlockInfo(levelId))
    facing = SpeedClutches.placementFacing(
        SpeedClutches.FACE_NAMES.index(preferred) if preferred in SpeedClutches.FACE_NAMES else None,
        int(_getNearestLookingDirection(args)), isPlayerSneaking(args))
    args["auxData"] = facingToAux(name, SpeedClutches.FACE_NAMES[facing])


class CentrifugalClutchPlacement(PlacementRules):
    BLOCK_ID = SpeedClutches.CENTRIFUGAL

    def onPlace(self, args):
        _place(self.BLOCK_ID, args)


class FreewheelClutchPlacement(PlacementRules):
    BLOCK_ID = SpeedClutches.FREEWHEEL

    def onPlace(self, args):
        _place(self.BLOCK_ID, args)


def _modifier(entity, face, sourceFace):
    comp = entity.getComponent(SpeedClutches.COMPONENT)
    facing = facingOf(entity)
    if comp is None or facing < 0:
        return 1.0
    return SpeedClutches.modifier(facing, bool(comp.uncoupled), face)


def _reattach(blockPos, dimensionId):
    serverWorld = ServerWorld()
    entity = serverWorld.getEntityByPos(blockPos, dimensionId)
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if entity is None or not kineticSystem:
        return
    kineticSystem._attachKinetics(entity)
    entity._ccMemory.settle = 0


def _setUncoupled(entity, uncoupled):
    states = {SpeedClutches.UNCOUPLED_STATE: uncoupled}
    compFactory.CreateBlockState(levelId).SetBlockStates(tuple(entity.blockPos), states, entity.dimensionId)
    entity.getComponent(SpeedClutches.COMPONENT).uncoupled = uncoupled


class _Memory(object):

    def __init__(self, speed):
        self.settle = 0
        self.speed = speed
        self.facingSpeed = None
        self.held = None


def _switch(entity, uncoupled, dropped):
    serverWorld, memory = ServerWorld(), entity._ccMemory
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if kineticSystem:
        kineticSystem._detachKinetics(entity)
        if dropped:
            kineticSystem.getPropagator().detachSource(entity)
            memory.speed, memory.facingSpeed = 0.0, None
    if uncoupled is not None:
        _setUncoupled(entity, uncoupled)
    memory.settle = SETTLE_TICKS
    serverWorld.scheduleTick(tuple(entity.blockPos), entity.dimensionId, 1, _reattach)


def _isFedFromFacing(entity):
    return SpeedClutches.fedFromFacing(facingOf(entity), entity.blockPos, entity.getComponent("NetworkComponent").source)


def _speedOfSource(entity):
    source = ServerWorld().getEntityByPos(tuple(entity.getComponent("NetworkComponent").source), entity.dimensionId)
    network = source.getComponent("NetworkComponent") if source is not None else None
    return network.theoreticalSpeed if network is not None else 0.0


def _isCarriedAway(entity, coupled, facingSpeed):
    memory = entity._ccMemory
    suspect = coupled and bool(facingSpeed) and memory.facingSpeed not in (None, facingSpeed)
    if suspect and NetworkPresence.isAwaited(entity):
        return False
    memory.facingSpeed = facingSpeed
    return suspect and not _isDrivenFromBehind(entity)


def _isDrivenFromBehind(entity):
    kineticSystem = ServerWorld().getSystem(KineticConnectSystem)
    propagator, facingSource = kineticSystem.getPropagator(), entity.getComponent("NetworkComponent").source
    seen, waiting = {entity}, [entity]
    while waiting:
        current = waiting.pop()
        if current is not entity and kineticSystem.generatedSpeedOf(current):
            return True
        for neighbour, _forward, _reverse in propagator.connectedNeighbours(current):
            if neighbour not in seen and not (current is entity and tuple(neighbour.blockPos) == tuple(facingSource)):
                seen.add(neighbour)
                waiting.append(neighbour)
    return False


def _isRebuilding():
    return bool(getattr(ServerWorld().getSystem(KineticConnectSystem), "_rebuildDepth", 0))


def _judge(entity):
    memory = entity._ccMemory
    comp, network = entity.getComponent(SpeedClutches.COMPONENT), entity.getComponent("NetworkComponent")
    speed = network.theoreticalSpeed
    fedFromFacing = _isFedFromFacing(entity)
    if _isCarriedAway(entity, not comp.uncoupled, (speed if fedFromFacing else 0.0) if network.source else None):
        return True, True
    if memory.settle > 0:
        memory.settle -= 1
        return None
    if not speed and not comp.uncoupled and NetworkPresence.isAwaited(entity):
        return None
    if comp.uncoupled and speed and fedFromFacing and _speedOfSource(entity) != memory.held:
        return None, True
    lastSpeed, memory.speed = memory.speed, speed
    uncoupled = SpeedClutches.judge(entity.blockName, lastSpeed, speed, bool(network.overStressed), bool(comp.uncoupled),
                                    int(comp.threshold), int(comp.direction))
    if uncoupled is None:
        return None
    if uncoupled and fedFromFacing:
        memory.held = _speedOfSource(entity)
        return True, not _isDrivenFromBehind(entity)
    return uncoupled, False


def setSetting(blockPos, dimensionId, field, value):
    entity = ServerWorld().getEntityByPos(tuple(blockPos), dimensionId)
    comp = entity.getComponent(SpeedClutches.COMPONENT) if entity is not None else None
    if comp is None or getattr(comp, field) == value:
        return False
    setattr(comp, field, value)
    return True


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedSpeedClutchSystem(System):
        requiredComponents = [SpeedClutches.COMPONENT, "NetworkComponent"]

        def onEntityAdded(self, entity):
            super(CreateConnectedSpeedClutchSystem, self).onEntityAdded(entity)
            rebuilding = _isRebuilding()
            entity._ccMemory = _Memory(None if rebuilding else 0.0)
            comp = entity.getComponent(SpeedClutches.COMPONENT)
            states = getBlockStates(entity.blockPos, entity.dimensionId) or {}
            comp.uncoupled = bool(states.get(SpeedClutches.UNCOUPLED_STATE))
            if not rebuilding and not comp.uncoupled:
                _setUncoupled(entity, True)

        def update(self, dt=0):
            verdicts = [(entity, _judge(entity)) for entity in self._matchedEntities if entity.active]
            for entity, verdict in verdicts:
                if verdict is not None:
                    _switch(entity, *verdict)


def registerSpeedClutches(ctx):
    registerBlocks(ctx.ext)
    registerValueBoxes(ctx.ext)
    for name in SpeedClutches.BLOCKS:
        splitShafts.register(name, _modifier)
    _registerSystem()
