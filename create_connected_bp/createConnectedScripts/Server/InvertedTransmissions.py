# -*- coding: utf-8 -*-

from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld, _refreshGearshiftPowered
from ..CreateSDK.ServerPlacements import ClutchPlacement, getAuxFromBlockStates
from ..QuModLibs.Server import levelId, serverApi
from ..Shared.InvertedTransmissions import (INVERTED_CLUTCH, INVERTED_GEARSHIFT, chargeChange, chargedFor,
                                            registerBlocks)
from .EventListen import listenServerEvent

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


def _setClutchCharged(blockPos, dimensionId, charged, reattachNextTick):
    serverWorld = ServerWorld()
    entity = serverWorld.getEntityByPos(blockPos, dimensionId)
    if not entity:
        compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, {"create:charged": charged}, dimensionId)
        return
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if not kineticSystem:
        return
    kineticSystem._detachKinetics(entity)
    compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, {"create:charged": charged}, dimensionId)
    rpmComp = entity.getComponent("RPMComponent")
    if rpmComp:
        rpmComp.clutchPowered = charged
    if reattachNextTick:
        serverWorld.scheduleTick(blockPos, dimensionId, 1, _reattachClutch)


def _reattachClutch(blockPos, dimensionId):
    serverWorld = ServerWorld()
    entity = serverWorld.getEntityByPos(blockPos, dimensionId)
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if entity and kineticSystem:
        kineticSystem._attachKinetics(entity)


def _onStrengthChanged(args):
    blockName = args.get("blockName", "")
    if blockName != INVERTED_CLUTCH and blockName != INVERTED_GEARSHIFT:
        return
    change = chargeChange(args["oldStrength"], args["newStrength"])
    if change is None:
        return
    charged, reattachNextTick = change
    blockPos = (args["posX"], args["posY"], args["posZ"])
    dimensionId = args["dimensionId"]
    if blockName == INVERTED_GEARSHIFT:
        _refreshGearshiftPowered(blockPos, dimensionId, charged, True)
    else:
        _setClutchCharged(blockPos, dimensionId, charged, reattachNextTick)


def _onPlaced(args):
    blockName = args.get("blockName", "")
    if blockName != INVERTED_CLUTCH and blockName != INVERTED_GEARSHIFT:
        return
    blockPos = (args["posX"], args["posY"], args["posZ"])
    dimensionId = args["dimension"]
    charged = chargedFor(_signalAt(blockPos, dimensionId))
    if blockName == INVERTED_GEARSHIFT:
        _refreshGearshiftPowered(blockPos, dimensionId, charged, False)
        return
    states = compFactory.CreateBlockState(levelId).GetBlockStates(blockPos, dimensionId) or {}
    if bool(states.get("create:charged")) != charged:
        _setClutchCharged(blockPos, dimensionId, charged, not charged)


def registerInvertedTransmissions(ctx):
    registerBlocks(ctx.ext)
    listenServerEvent("BlockStrengthChangedServerEvent", _onStrengthChanged)
    listenServerEvent("ServerPlaceBlockEntityEvent", _onPlaced)
