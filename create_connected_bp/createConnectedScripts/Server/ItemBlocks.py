# -*- coding: utf-8 -*-

from ..CreateSDK.ServerPlacements import PlacementRules
from ..Shared.ItemBlocks import BLOCKS


def _placementClass(blockId):
    class CreateConnectedItemBlockPlacement(PlacementRules):
        BLOCK_ID = blockId

        def onPlace(self, args):
            args["cancel"] = True

    return CreateConnectedItemBlockPlacement


def registerItemBlocks(ctx):
    for blockId in BLOCKS:
        _placementClass(blockId)
