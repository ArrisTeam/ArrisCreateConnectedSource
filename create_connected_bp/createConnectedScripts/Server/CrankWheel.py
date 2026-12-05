# -*- coding: utf-8 -*-

from ..CreateSDK.KineticPlacement import _getNearestLookingDirection, canPlaceBlock, facingToAux, isPlayerSneaking
from ..CreateSDK.RemovalGuards import isGuardedRemoval
from ..CreateSDK.ServerInteractions import _handCrankInteraction, onBlock, onMatch
from ..CreateSDK.ServerKinetics import IRotate, ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import CrankWheel
from ..Shared.CrankWheelEcs import registerBlocks, registerPaletteBlockPoses
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

WRENCH = "create:wrench"
WRENCH_TURN_PRIORITY = 55


def _cogAxisAt(pos, dimensionId):
    entity = ServerWorld().getEntityByPos(tuple(pos), dimensionId)
    if entity is None or not (IRotate.isSmallCog(entity) or IRotate.isLargeCog(entity)):
        return None
    return IRotate.getRotationAxis(entity)


def _validPosition(name, pos, facing, dimensionId):
    return canPlaceBlock(name, tuple(pos), CrankWheel.AXES[facing], dimensionId, compFactory.CreateBlockInfo(levelId), True,
                         compFactory.CreateBlockState(levelId))


def _place(name, args):
    pos, dimensionId = (args["x"], args["y"], args["z"]), args["dimensionId"]
    axes = [_cogAxisAt(CrankWheel.neighbor(pos, side), dimensionId) for side in range(6)]
    facing = CrankWheel.placementFacing(CrankWheel.preferredFacing(axes), int(args.get("face", 1)),
                                        int(_getNearestLookingDirection(args)), isPlayerSneaking(args))
    if not _validPosition(name, pos, facing, dimensionId):
        args["cancel"] = True
        return
    args["auxData"] = facingToAux(name, CrankWheel.FACE_NAMES[facing])


class CreateConnectedCrankWheelPlacement(PlacementRules):
    BLOCK_ID = CrankWheel.CRANK_WHEEL

    def onPlace(self, args):
        _place(self.BLOCK_ID, args)


class CreateConnectedLargeCrankWheelPlacement(PlacementRules):
    BLOCK_ID = CrankWheel.LARGE_CRANK_WHEEL

    def onPlace(self, args):
        _place(self.BLOCK_ID, args)


def _wrenchTurns(ctx):
    return ctx.blockName in CrankWheel.WHEELS and not ctx.sneaking and ctx.handItemName == WRENCH


def _onNeighborChanged(args):
    name = args.get("blockName")
    if name not in CrankWheel.WHEELS:
        return
    pos, dimensionId = (args["posX"], args["posY"], args["posZ"]), args["dimensionId"]
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId) or {}
    face = states.get("minecraft:facing_direction")
    if face not in CrankWheel.FACE_NAMES:
        return
    facing = CrankWheel.FACE_NAMES.index(face)
    if (args["neighborPosX"], args["neighborPosY"], args["neighborPosZ"]) != CrankWheel.neighbor(pos,
                                                                                              CrankWheel.backSide(facing)):
        return
    if _validPosition(name, pos, facing, dimensionId) or isGuardedRemoval(pos, dimensionId):
        return
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": "minecraft:air"}, 1, dimensionId)


def registerCrankWheels(ctx):
    ext = ctx.ext
    registerBlocks(ext)
    registerPaletteBlockPoses(ctx)
    for name in sorted(CrankWheel.WHEELS):
        onBlock(name, cancelUI=True, deployerUsable=True)(_handCrankInteraction)
        if ctx.hasCapability("brittle_blocks"):
            ext.registerBrittleBlock(name)
    onMatch(_wrenchTurns, priority=WRENCH_TURN_PRIORITY)(_handCrankInteraction)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
