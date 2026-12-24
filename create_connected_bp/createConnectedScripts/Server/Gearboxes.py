# -*- coding: utf-8 -*-

from ..CreateSDK.DirectedPlacement import _playWrenchRotateSound
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.ServerGearboxes import (GearboxWrenchBehaviour, _axisToPosDir, _dirToAxis, _getClockWise,
                                         _getPlayerHorizontalAxis, _getPreferredHorizontalAxis)
from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..CreateSDK.ServerRedstone import getBlockStates
from ..CreateSDK.SplitShafts import server as splitShafts
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Gearboxes
from ..Shared.GearboxesEcs import jeAxisOf, registerBlocks

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 5


def _placementStates(blockName, createAxis):
    states = {"create:mode": "block"}
    if createAxis is not None:
        states["create:axis"] = createAxis
    if Gearboxes.BLOCKS[blockName][0] == Gearboxes.KIND_BRASS:
        states.update(zip(Gearboxes.FLIP_STATES, Gearboxes.DEFAULT_FLIPS))
    return states


class _FlatPlacement(PlacementRules):
    def onPlace(self, args):
        aux = getAuxFromBlockStates(self.BLOCK_ID, _placementStates(self.BLOCK_ID, None))
        if aux is not None:
            args["auxData"] = aux


class _VerticalPlacement(PlacementRules):

    def onPlace(self, args):
        blockPos = (args["x"], args["y"], args["z"])
        axis = _getPreferredHorizontalAxis(blockPos, args["dimensionId"], compFactory.CreateBlockInfo(levelId))
        if axis is None:
            axis = _getPlayerHorizontalAxis(args.get("entityId", ""))
        aux = getAuxFromBlockStates(self.BLOCK_ID, _placementStates(self.BLOCK_ID, axis))
        if aux is not None:
            args["auxData"] = aux


class ParallelGearboxPlacement(_FlatPlacement):
    BLOCK_ID = Gearboxes.PARALLEL


class VerticalParallelGearboxPlacement(_VerticalPlacement):
    BLOCK_ID = Gearboxes.VERTICAL_PARALLEL


class SixWayGearboxPlacement(_FlatPlacement):
    BLOCK_ID = Gearboxes.SIX_WAY


class VerticalSixWayGearboxPlacement(_VerticalPlacement):
    BLOCK_ID = Gearboxes.VERTICAL_SIX_WAY


class BrassGearboxPlacement(_FlatPlacement):
    BLOCK_ID = Gearboxes.BRASS


class VerticalBrassGearboxPlacement(_VerticalPlacement):
    BLOCK_ID = Gearboxes.VERTICAL_BRASS


def _flipsAt(entity):
    kept = getattr(entity, "_leftStates", None)
    return Gearboxes.flipsFromStates(kept if kept is not None else getBlockStates(entity.blockPos, entity.dimensionId) or {})


def _modifier(entity, face, sourceFace):
    name = entity.blockName
    flips = Gearboxes.DEFAULT_FLIPS
    if sourceFace is not None and Gearboxes.BLOCKS[name][0] == Gearboxes.KIND_BRASS:
        flips = _flipsAt(entity)
    return Gearboxes.modifier(name, jeAxisOf(entity), flips, face, sourceFace)


def _syncFlips(entity):
    comp = entity.getComponent(Gearboxes.COMPONENT)
    if comp is not None and Gearboxes.BLOCKS[entity.blockName][0] == Gearboxes.KIND_BRASS:
        comp.flips = Gearboxes.flipsToMask(_flipsAt(entity))


def _rotate(entity, clickedFace):
    kind = Gearboxes.BLOCKS[entity.blockName][0]
    axis = jeAxisOf(entity)
    newAxis = _dirToAxis(_getClockWise(_axisToPosDir(axis), _dirToAxis(clickedFace)))
    if newAxis == axis:
        return
    name, createAxis = Gearboxes.placementFor(kind, newAxis)
    aux = getAuxFromBlockStates(name, _placementStates(name, createAxis))
    if aux is None:
        return
    blockPos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    GearboxWrenchBehaviour._switchBlock(blockPos, dimensionId, name, aux)
    _playWrenchRotateSound(blockPos, dimensionId=dimensionId)


def _flip(entity, clickedFace):
    flips = Gearboxes.toggledFlips(clickedFace, jeAxisOf(entity), _flipsAt(entity))
    if flips is None:
        return
    blockPos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    kineticSystem = ServerWorld().getSystem(KineticConnectSystem)
    if kineticSystem:
        kineticSystem._detachKinetics(entity)
        kineticSystem.getPropagator().detachSource(entity)
    compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, dict(zip(Gearboxes.FLIP_STATES, flips)),
                                                         dimensionId)
    _syncFlips(entity)
    if kineticSystem:
        kineticSystem.restartKinetics(entity)


def onWrenched(entity, clickedFace):
    if Gearboxes.BLOCKS[entity.blockName][0] == Gearboxes.KIND_BRASS:
        _flip(entity, clickedFace)
    else:
        _rotate(entity, clickedFace)


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedGearboxSystem(System):
        requiredComponents = [Gearboxes.COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateConnectedGearboxSystem, self).onEntityAdded(entity)
            _syncFlips(entity)


def registerGearboxes(ctx):
    registerBlocks(ctx.ext)
    for name in Gearboxes.BLOCKS:
        splitShafts.register(name, _modifier)
    _registerSystem()
