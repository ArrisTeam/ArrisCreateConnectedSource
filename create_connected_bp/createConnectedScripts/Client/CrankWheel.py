# -*- coding: utf-8 -*-

from ..CreateSDK.ClientPlacements import CreativeMotorPlacement
from ..Shared import CrankWheel
from ..Shared.CrankWheelEcs import registerBlocks, registerPaletteBlockPoses


class CreateConnectedCrankWheelPlacement(CreativeMotorPlacement):
    BLOCK_ID = CrankWheel.CRANK_WHEEL


class CreateConnectedLargeCrankWheelPlacement(CreativeMotorPlacement):
    BLOCK_ID = CrankWheel.LARGE_CRANK_WHEEL


def registerCrankWheelsClient(ctx):
    registerBlocks(ctx.ext)
    registerPaletteBlockPoses(ctx)
