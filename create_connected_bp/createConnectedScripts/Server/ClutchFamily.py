# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld
from ..CreateSDK.ServerPlacements import ClutchPlacement, getAuxFromBlockStates
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Brake, OverstressClutch
from ..Shared.ClutchFamilyEcs import registerBlocks, registerValueBoxes
from . import Advancements, NetworkPresence
from .SignalWatch import beforeWrite, watchState

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 510


def _signalAt(blockPos, dimensionId):
    return compFactory.CreateRedStone(levelId).GetStrength(blockPos, dimensionId) or 0


def _blockStates(blockPos, dimensionId):
    return compFactory.CreateBlockState(levelId).GetBlockStates(blockPos, dimensionId) or {}


def _setBlockStates(blockPos, dimensionId, states):
    compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, states, dimensionId)


class BrakePlacement(ClutchPlacement):
    BLOCK_ID = Brake.BRAKE


class OverstressClutchPlacement(ClutchPlacement):
    BLOCK_ID = OverstressClutch.OVERSTRESS_CLUTCH

    def onPlace(self, args):
        ClutchPlacement.onPlace(self, args)
        blockPos = (args["x"], args["y"], args["z"])
        states = {
            "create:axis": args["_axisStr"],
            "create:mode": "block",
            "create:charged": False,
            OverstressClutch.POWERED_STATE: _signalAt(blockPos, args["dimensionId"]) > 0,
        }
        aux = getAuxFromBlockStates(self.BLOCK_ID, states)
        if aux is not None:
            args["auxData"] = aux


def _checkOverpowered(entity):
    comp = entity.getComponent(Brake.COMPONENT)
    if not comp.powered:
        comp.overpowered = False
        return
    network = entity.getComponent("NetworkComponent")
    if comp.overpowered or not comp.owner or network is None or abs(network.getSpeed()) <= Brake.OVERPOWERED_RPM:
        return
    if not NetworkPresence.isAwaited(entity):
        comp.overpowered = True
        Advancements.awardOwner(entity)


def _switchClutch(entity, uncoupled):
    serverWorld = ServerWorld()
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    blockPos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    if kineticSystem:
        kineticSystem._detachKinetics(entity)
    beforeWrite(blockPos, dimensionId)
    _setBlockStates(blockPos, dimensionId, {"create:charged": uncoupled})
    rpmComp = entity.getComponent("RPMComponent")
    if rpmComp:
        rpmComp.clutchPowered = uncoupled
    if kineticSystem:
        kineticSystem._attachKinetics(entity)


def _overstressed(entity):
    network = entity.getComponent("NetworkComponent")
    return bool(network and network.overStressed)


def resetClutch(entity):
    comp = entity.getComponent(OverstressClutch.COMPONENT)
    if comp and OverstressClutch.canReset(comp.clutchState, _overstressed(entity)):
        comp.clutchState, comp.delay = OverstressClutch.COUPLED, 0
        _switchClutch(entity, False)


def setMaxDelay(blockPos, dimensionId, value):
    entity = ServerWorld().getEntityByPos(tuple(blockPos), dimensionId)
    comp = entity.getComponent(OverstressClutch.COMPONENT) if entity else None
    if comp is None:
        return False
    value = OverstressClutch.clampDelay(value)
    if comp.maxDelay == value:
        return False
    comp.maxDelay = value
    comp.delay = max(0, min(comp.delay, value))
    return True


def _entityWith(blockPos, dimensionId, component):
    entity = ServerWorld().getEntityByPos(tuple(blockPos), dimensionId)
    return entity if entity is not None and entity.getComponent(component) is not None else None


def _setBrakePowered(blockPos, dimensionId, powered):
    _setBlockStates(blockPos, dimensionId, {"create:charged": powered})
    _alignBrake(blockPos, dimensionId)


def _alignBrake(blockPos, dimensionId):
    entity = _entityWith(blockPos, dimensionId, Brake.COMPONENT)
    if entity is None:
        return
    powered = bool(_blockStates(tuple(blockPos), dimensionId).get("create:charged"))
    entity.getComponent(Brake.COMPONENT).powered = powered
    consumer = entity.getComponent("StressConsumerComponent")
    if consumer is not None:
        consumer.baseStress = Brake.stressFor(powered)
        ServerWorld().notify("consumer:reactivate", entity.id)


def _setClutchPowered(blockPos, dimensionId, powered):
    _setBlockStates(blockPos, dimensionId, {OverstressClutch.POWERED_STATE: powered})
    entity = _entityWith(blockPos, dimensionId, OverstressClutch.COMPONENT)
    if entity is not None:
        entity.getComponent(OverstressClutch.COMPONENT).powered = powered
        if powered:
            resetClutch(entity)


def _alignClutch(blockPos, dimensionId):
    entity = _entityWith(blockPos, dimensionId, OverstressClutch.COMPONENT)
    if entity is None:
        return
    comp = entity.getComponent(OverstressClutch.COMPONENT)
    states = _blockStates(tuple(blockPos), dimensionId)
    comp.powered = bool(states.get(OverstressClutch.POWERED_STATE))
    if states.get("create:charged"):
        comp.clutchState = OverstressClutch.UNCOUPLED
    elif comp.clutchState == OverstressClutch.UNCOUPLED:
        comp.clutchState = OverstressClutch.COUPLED


def _tickClutch(entity):
    comp = entity.getComponent(OverstressClutch.COMPONENT)
    state, delay, action = OverstressClutch.tick(comp.clutchState, comp.powered, _overstressed(entity), comp.delay,
                                                 comp.maxDelay)
    if action and NetworkPresence.isAwaited(entity):
        return
    if state != comp.clutchState:
        comp.clutchState = state
    if delay != comp.delay:
        comp.delay = delay
    if action == OverstressClutch.UNCOUPLE:
        _switchClutch(entity, True)
        Advancements.awardOwner(entity)
    elif action == OverstressClutch.COUPLE:
        _switchClutch(entity, False)


def _registerSystems():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedBrakeSystem(System):
        requiredComponents = [Brake.COMPONENT]

        def __init__(self, world):
            super(CreateConnectedBrakeSystem, self).__init__(world)
            self._ticks = 0

        def onEntityAdded(self, entity):
            super(CreateConnectedBrakeSystem, self).onEntityAdded(entity)
            ServerWorld().scheduleTick(tuple(entity.blockPos), entity.dimensionId, 1, _alignBrake)

        def update(self, dt=0):
            self._ticks += 1
            if self._ticks % Brake.SMOKE_INTERVAL == 0 and Advancements.attached():
                for entity in list(self._matchedEntities):
                    if entity.active:
                        _checkOverpowered(entity)

    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY + 1)
    class CreateConnectedOverstressClutchSystem(System):
        requiredComponents = [OverstressClutch.COMPONENT, "NetworkComponent"]

        def onEntityAdded(self, entity):
            super(CreateConnectedOverstressClutchSystem, self).onEntityAdded(entity)
            ServerWorld().scheduleTick(tuple(entity.blockPos), entity.dimensionId, 1, _alignClutch)

        def update(self, dt=0):
            for entity in list(self._matchedEntities):
                if entity.active:
                    _tickClutch(entity)


def registerClutchFamily(ctx):
    registerBlocks(ctx.ext)
    registerValueBoxes(ctx.ext)
    _registerSystems()
    watchState(Brake.BRAKE, "create:charged", _setBrakePowered)
    watchState(OverstressClutch.OVERSTRESS_CLUTCH, OverstressClutch.POWERED_STATE, _setClutchPowered)
