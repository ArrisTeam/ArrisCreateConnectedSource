# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.KineticPlacement import DirectionalKineticPlacement
from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld
from ..CreateSDK.ServerRedstone import getBlockStates
from ..CreateSDK.SplitShafts import server as splitShafts
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import SpeedClutches
from ..Shared.SpeedClutchesEcs import facingOf, registerBlocks, registerValueBoxes

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 5
SETTLE_TICKS = 2


class CentrifugalClutchPlacement(DirectionalKineticPlacement):
    BLOCK_ID = SpeedClutches.CENTRIFUGAL


class FreewheelClutchPlacement(DirectionalKineticPlacement):
    BLOCK_ID = SpeedClutches.FREEWHEEL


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
    if entity is not None and kineticSystem:
        kineticSystem._attachKinetics(entity)


def _switch(entity, comp, uncoupled):
    blockPos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    serverWorld = ServerWorld()
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if kineticSystem:
        kineticSystem._detachKinetics(entity)
    compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, {SpeedClutches.UNCOUPLED_STATE: uncoupled},
                                                         dimensionId)
    comp.uncoupled = uncoupled
    entity._ccSettleTicks = SETTLE_TICKS
    serverWorld.scheduleTick(blockPos, dimensionId, 1, _reattach)


def _evaluate(entity):
    settle = getattr(entity, "_ccSettleTicks", 0)
    if settle > 0:
        entity._ccSettleTicks = settle - 1
        return
    comp = entity.getComponent(SpeedClutches.COMPONENT)
    network = entity.getComponent("NetworkComponent")
    if comp is None or network is None:
        return
    uncoupled = SpeedClutches.nextCoupling(entity.blockName, network.theoreticalSpeed, bool(network.overStressed),
                                           bool(comp.uncoupled), int(comp.threshold), int(comp.direction))
    if uncoupled is not None:
        _switch(entity, comp, uncoupled)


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
            states = getBlockStates(entity.blockPos, entity.dimensionId) or {}
            entity.getComponent(SpeedClutches.COMPONENT).uncoupled = bool(states.get(SpeedClutches.UNCOUPLED_STATE))

        def update(self, dt=0):
            for entity in list(self._matchedEntities):
                if entity.active:
                    _evaluate(entity)


def registerSpeedClutches(ctx):
    registerBlocks(ctx.ext)
    registerValueBoxes(ctx.ext)
    for name in SpeedClutches.BLOCKS:
        splitShafts.register(name, _modifier)
    _registerSystem()
