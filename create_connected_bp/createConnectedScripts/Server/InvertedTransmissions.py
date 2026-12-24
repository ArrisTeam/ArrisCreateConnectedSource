# -*- coding: utf-8 -*-

from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld, _refreshGearshiftPowered
from ..CreateSDK.ServerPlacements import ClutchPlacement, getAuxFromBlockStates
from ..QuModLibs.Server import levelId, serverApi
from ..Shared.InvertedTransmissions import INVERTED_CLUTCH, INVERTED_GEARSHIFT, chargedFor, registerBlocks
from .SignalWatch import watchState

compFactory = serverApi.GetEngineCompFactory()


def _signalAt(blockPos, dimensionId):
    return compFactory.CreateRedStone(levelId).GetStrength(blockPos, dimensionId) or 0


def _placeWithInvertedCharge(placement, args):
    blockPos = (args["x"], args["y"], args["z"])
    states = {
        "create:axis": args["_axisStr"],
        "create:mode": "block",
        "create:charged": chargedFor(_signalAt(blockPos, args["dimensionId"])),
    }
    aux = getAuxFromBlockStates(placement.BLOCK_ID, states)
    if aux is not None:
        args["auxData"] = aux


class InvertedClutchPlacement(ClutchPlacement):
    BLOCK_ID = INVERTED_CLUTCH

    def onPlace(self, args):
        ClutchPlacement.onPlace(self, args)
        _placeWithInvertedCharge(self, args)


class InvertedGearshiftPlacement(ClutchPlacement):
    BLOCK_ID = INVERTED_GEARSHIFT

    def onPlace(self, args):
        ClutchPlacement.onPlace(self, args)
        _placeWithInvertedCharge(self, args)


def _setClutchPowered(blockPos, dimensionId, powered):
    serverWorld = ServerWorld()
    entity = serverWorld.getEntityByPos(blockPos, dimensionId)
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if entity and kineticSystem:
        kineticSystem._detachKinetics(entity)
    compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, {"create:charged": not powered}, dimensionId)
    if not entity:
        if hasattr(kineticSystem, "switchedAway"):
            kineticSystem.switchedAway([blockPos], dimensionId)
        return
    rpmComp = entity.getComponent("RPMComponent")
    if rpmComp:
        rpmComp.clutchPowered = not powered
    if kineticSystem and powered:
        serverWorld.scheduleTick(blockPos, dimensionId, 1, _reattachClutch)


def _reattachClutch(blockPos, dimensionId):
    serverWorld = ServerWorld()
    entity = serverWorld.getEntityByPos(blockPos, dimensionId)
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if entity and kineticSystem:
        kineticSystem._attachKinetics(entity)


def _setGearshiftPowered(blockPos, dimensionId, powered):
    _refreshGearshiftPowered(blockPos, dimensionId, not powered, False)


def registerInvertedTransmissions(ctx):
    registerBlocks(ctx.ext)
    watchState(INVERTED_CLUTCH, "create:charged", _setClutchPowered, whenPowered=False)
    watchState(INVERTED_GEARSHIFT, "create:charged", _setGearshiftPowered, whenPowered=False)
