# -*- coding: utf-8 -*-

from ..CreateSDK.ClientPlacements import CreativeMotorPlacement
from ..Shared import KineticBridge
from ..Shared.KineticBridgeEcs import registerBlocks, registerPaletteBlockPoses, registerValueBoxes


class CreateConnectedKineticBridgePlacement(CreativeMotorPlacement):
    BLOCK_ID = KineticBridge.BRIDGE


class CreateConnectedKineticBridgeDestinationPlacement(CreativeMotorPlacement):
    BLOCK_ID = KineticBridge.DESTINATION


def registerKineticBridgeClient(ctx):
    registerBlocks(ctx.ext)
    registerValueBoxes(ctx.ext)
    registerPaletteBlockPoses(ctx)
