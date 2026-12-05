# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld
from ..CreateSDK.ServerPlacements import ClutchPlacement, getAuxFromBlockStates
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Brake, OverstressClutch
from ..Shared.ClutchFamilyEcs import registerBlocks, registerValueBoxes
from .EventListen import listenServerEvent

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


def _applyBrakeStress(entity, powered):
    entity.getComponent(Brake.COMPONENT).powered = powered
    consumer = entity.getComponent("StressConsumerComponent")
    stress = Brake.stressFor(powered)
    if consumer is not None and float(consumer.baseStress or 0.0) != stress:
        consumer.baseStress = stress
        ServerWorld().notify("consumer:reactivate", entity.id)


def _switchClutch(entity, uncoupled):
    serverWorld = ServerWorld()
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    blockPos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    if kineticSystem:
        kineticSystem._detachKinetics(entity)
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


def _onStrengthChanged(args):
    blockName = args.get("blockName", "")
    if blockName != Brake.BRAKE and blockName != OverstressClutch.OVERSTRESS_CLUTCH:
        return
    powered = (args["newStrength"] or 0) > 0
    if ((args["oldStrength"] or 0) > 0) == powered:
        return
    blockPos = (args["posX"], args["posY"], args["posZ"])
    dimensionId = args["dimensionId"]
    entity = ServerWorld().getEntityByPos(blockPos, dimensionId)
    if blockName == Brake.BRAKE:
        _setBlockStates(blockPos, dimensionId, {"create:charged": powered})
        if entity:
            _applyBrakeStress(entity, powered)
        return
    _setBlockStates(blockPos, dimensionId, {OverstressClutch.POWERED_STATE: powered})
    if entity:
        entity.getComponent(OverstressClutch.COMPONENT).powered = powered


def _onPlaced(args):
    blockName = args.get("blockName", "")
    if blockName != Brake.BRAKE and blockName != OverstressClutch.OVERSTRESS_CLUTCH:
        return
    blockPos = (args["posX"], args["posY"], args["posZ"])
    dimensionId = args["dimension"]
    state = "create:charged" if blockName == Brake.BRAKE else OverstressClutch.POWERED_STATE
    stored = bool(_blockStates(blockPos, dimensionId).get(state))
    _onStrengthChanged({"blockName": blockName, "posX": blockPos[0], "posY": blockPos[1], "posZ": blockPos[2],
                        "dimensionId": dimensionId, "oldStrength": 15 if stored else 0,
                        "newStrength": _signalAt(blockPos, dimensionId)})


def _entityWith(blockPos, dimensionId, component):
    entity = ServerWorld().getEntityByPos(tuple(blockPos), dimensionId)
    return entity if entity is not None and entity.getComponent(component) is not None else None


def _syncBrake(blockPos, dimensionId):
    entity = _entityWith(blockPos, dimensionId, Brake.COMPONENT)
    if entity is not None:
        _applyBrakeStress(entity, bool(_blockStates(tuple(blockPos), dimensionId).get("create:charged")))


def _syncClutch(blockPos, dimensionId):
    entity = _entityWith(blockPos, dimensionId, OverstressClutch.COMPONENT)
    if entity is not None:
        _syncClutchFromBlock(entity)


def _syncClutchFromBlock(entity):
    comp = entity.getComponent(OverstressClutch.COMPONENT)
    states = _blockStates(tuple(entity.blockPos), entity.dimensionId)
    comp.powered = bool(states.get(OverstressClutch.POWERED_STATE))
    if states.get("create:charged"):
        comp.clutchState = OverstressClutch.UNCOUPLED
    elif comp.clutchState == OverstressClutch.UNCOUPLED:
        comp.clutchState = OverstressClutch.COUPLED


def _tickClutch(entity):
    comp = entity.getComponent(OverstressClutch.COMPONENT)
    state, delay, action = OverstressClutch.tick(comp.clutchState, comp.powered, _overstressed(entity), comp.delay,
                                                 comp.maxDelay)
    if state != comp.clutchState:
        comp.clutchState = state
    if delay != comp.delay:
        comp.delay = delay
    if action == OverstressClutch.UNCOUPLE:
        _switchClutch(entity, True)
    elif action == OverstressClutch.COUPLE:
        _switchClutch(entity, False)


def _registerSystems():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedBrakeSystem(System):
        requiredComponents = [Brake.COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateConnectedBrakeSystem, self).onEntityAdded(entity)
            ServerWorld().scheduleTick(tuple(entity.blockPos), entity.dimensionId, 1, _syncBrake)

    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY + 1)
    class CreateConnectedOverstressClutchSystem(System):
        requiredComponents = [OverstressClutch.COMPONENT, "NetworkComponent"]

        def onEntityAdded(self, entity):
            super(CreateConnectedOverstressClutchSystem, self).onEntityAdded(entity)
            ServerWorld().scheduleTick(tuple(entity.blockPos), entity.dimensionId, 1, _syncClutch)

        def update(self, dt=0):
            for entity in list(self._matchedEntities):
                if entity.active:
                    _tickClutch(entity)


def registerClutchFamily(ctx):
    registerBlocks(ctx.ext)
    registerValueBoxes(ctx.ext)
    _registerSystems()
    listenServerEvent("BlockStrengthChangedServerEvent", _onStrengthChanged)
    listenServerEvent("ServerPlaceBlockEntityEvent", _onPlaced)
