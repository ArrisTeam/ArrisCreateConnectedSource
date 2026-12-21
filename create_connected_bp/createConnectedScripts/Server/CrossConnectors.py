# -*- coding: utf-8 -*-

from ..CreateSDK.Forwarding import forwardedEnds, register as registerForwarding
from ..CreateSDK.KineticPlacement import (DIRECTIONS, _getNearestLookingDirection, _neighborHasShaftTowards,
                                          getBlockStatesFromAux, isPlayerSneaking)
from ..CreateSDK.RemovalGuards import isGuardedRemoval, isSourceSnapshotLocked
from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..CreateSDK.WorldEffects import blockDestroyParticle, playBlockBreakSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import CrossConnectors
from ..Shared.CrossConnectorsEcs import axisOf, registerBlocks
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()
_OFFSETS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))


def _neighbor(pos, side):
    offset = _OFFSETS[side]
    return (pos[0] + offset[0], pos[1] + offset[1], pos[2] + offset[2])


def _shaftSides(pos, dimensionId):
    sides = []
    blockInfo = compFactory.CreateBlockInfo(levelId)
    for side in range(6):
        neighborPos = _neighbor(pos, side)
        name = (blockInfo.GetBlockNew(neighborPos, dimensionId) or {}).get("name", "")
        toward = CrossConnectors.OPPOSITE[side]
        if name in CrossConnectors.BLOCKS:
            entity = ServerWorld().getEntityByPos(neighborPos, dimensionId)
            axis = axisOf(entity) if entity is not None else None
            if axis is not None and CrossConnectors.passes(axis, toward):
                sides.append(side)
        elif name and _neighborHasShaftTowards(neighborPos, name, dimensionId, DIRECTIONS[toward]):
            sides.append(side)
    return sides


class _ConnectorPlacement(PlacementRules):
    def onPlace(self, args):
        pos, dimensionId = (args["x"], args["y"], args["z"]), args["dimensionId"]
        axis = CrossConnectors.placementAxis(CrossConnectors.preferredAxis(_shaftSides(pos, dimensionId)),
                                             int(_getNearestLookingDirection(args)), int(args.get("face", 1)),
                                             isPlayerSneaking(args))
        aux = getAuxFromBlockStates(self.BLOCK_ID, {CrossConnectors.AXIS_STATE: axis})
        if aux is not None:
            args["auxData"] = aux


class CrossConnectorPlacement(_ConnectorPlacement):
    BLOCK_ID = CrossConnectors.CROSS_CONNECTOR


class AndesiteEncasedCrossConnectorPlacement(_ConnectorPlacement):
    BLOCK_ID = CrossConnectors.ANDESITE_ENCASED


class BrassEncasedCrossConnectorPlacement(_ConnectorPlacement):
    BLOCK_ID = CrossConnectors.BRASS_ENCASED


def _passes(entity, direction):
    axis = axisOf(entity)
    return axis is not None and CrossConnectors.passes(axis, direction)


def _restart(ends):
    kineticSystem = ServerWorld().getSystem(KineticConnectSystem)
    if not kineticSystem or not ends:
        return
    propagator = kineticSystem.getPropagator()
    for entity in ends:
        if entity.active:
            kineticSystem._detachKinetics(entity)
            propagator.detachSource(entity)
    for entity in ends:
        if entity.active:
            kineticSystem.restartKinetics(entity)


def _refreshPlaced(blockPos, dimensionId):
    serverWorld = ServerWorld()
    entity = serverWorld.getEntityByPos(blockPos, dimensionId)
    axis = axisOf(entity) if entity is not None and entity.blockName in CrossConnectors.BLOCKS else None
    if axis is None:
        return
    _restart(forwardedEnds(serverWorld, tuple(blockPos), dimensionId,
                           lambda direction: CrossConnectors.passes(axis, direction)))


def _refreshRemoved(blockPos, dimensionId, axis):
    serverWorld = ServerWorld()
    ends = forwardedEnds(serverWorld, tuple(blockPos), dimensionId, lambda direction: CrossConnectors.passes(axis, direction))
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if not kineticSystem or not ends:
        return
    propagator = kineticSystem.getPropagator()
    for entity in ends:
        kineticSystem._detachKinetics(entity)
        propagator.detachSource(entity)
    positions = [(tuple(entity.blockPos), entity.dimensionId) for entity in ends]
    serverWorld.scheduleTick(tuple(blockPos), dimensionId, 1, lambda pos, dim: _reattach(positions))


def _reattach(positions):
    serverWorld = ServerWorld()
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if not kineticSystem:
        return
    for pos, dimensionId in positions:
        entity = serverWorld.getEntityByPos(pos, dimensionId)
        if entity is not None:
            kineticSystem.restartKinetics(entity)


def _onPlaced(args):
    if args.get("blockName", "") not in CrossConnectors.BLOCKS:
        return
    blockPos = (args["posX"], args["posY"], args["posZ"])
    ServerWorld().scheduleTick(blockPos, args["dimension"], 1, _refreshPlaced)


def _onBlockRemove(args):
    name = args.get("fullName", "")
    if name not in CrossConnectors.BLOCKS:
        return
    pos, dimensionId = (args["x"], args["y"], args["z"]), args["dimension"]
    if isGuardedRemoval(pos, dimensionId) or isSourceSnapshotLocked(pos, dimensionId):
        return
    axis = (getBlockStatesFromAux(name, args.get("auxValue", 0)) or {}).get(CrossConnectors.AXIS_STATE)
    if axis in ("x", "y", "z"):
        _refreshRemoved(pos, dimensionId, axis)


def uncase(entity):
    blockPos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    axis = axisOf(entity)
    blockComp = compFactory.CreateBlockInfo(levelId)
    block = blockComp.GetBlockNew(blockPos, dimensionId) or {}
    if axis is None or block.get("name") not in CrossConnectors.ENCASED:
        return
    aux = getAuxFromBlockStates(CrossConnectors.CROSS_CONNECTOR, {CrossConnectors.AXIS_STATE: axis})
    if aux is None:
        return
    blockDestroyParticle(dimensionId, blockPos, block["name"], block.get("aux", 0))
    blockComp.SetBlockNew(blockPos, {"name": CrossConnectors.CROSS_CONNECTOR, "aux": aux}, 0, dimensionId)
    playBlockBreakSound(blockPos, block["name"], dimensionId=dimensionId)


def registerCrossConnectors(ctx):
    registerBlocks(ctx.ext)
    for name in CrossConnectors.BLOCKS:
        registerForwarding(name, _passes)
    if ctx.hasCapability("schematic_block_items"):
        ctx.ext.schematic.registerBlockItems(dict.fromkeys(CrossConnectors.ENCASED, CrossConnectors.CROSS_CONNECTOR))
    listenServerEvent("ServerPlaceBlockEntityEvent", _onPlaced)
    listenServerEvent("BlockRemoveServerEvent", _onBlockRemove)
