# -*- coding: utf-8 -*-

from ..CreateSDK.HarvestToolCheck import _isHarvestTool
from ..QuModLibs.Server import serverApi
from ..Shared.Copycats import shapeOf
from ..Shared.HarvestRules import PICKAXE_OR_AXE_BLOCKS
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()


def _onTryDestroy(args):
    name = args.get("fullName", "")
    if args.get("cancel") or (shapeOf(name) or name) not in PICKAXE_OR_AXE_BLOCKS:
        return
    playerId = args.get("playerId")
    if not playerId:
        return
    itemComp = compFactory.CreateItem(playerId)
    if not _isHarvestTool(itemComp.GetPlayerItem(0, itemComp.GetSelectSlotId(), True)):
        args["spawnResources"] = False


def registerHarvestTools(ctx):
    listenServerEvent("ServerPlayerTryDestroyBlockEvent", _onTryDestroy)
