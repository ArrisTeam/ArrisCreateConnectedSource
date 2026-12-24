# -*- coding: utf-8 -*-

from ..CreateSDK.HarvestToolCheck import _isHarvestTool
from ..QuModLibs.Server import serverApi
from ..Shared import Copycats
from ..Shared.HarvestRules import PICKAXE_OR_AXE_BLOCKS
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

_blocks = set(PICKAXE_OR_AXE_BLOCKS)


def _onTryDestroy(args):
    name = args.get("fullName", "")
    if args.get("cancel") or name not in _blocks:
        return
    playerId = args.get("playerId")
    if not playerId:
        return
    itemComp = compFactory.CreateItem(playerId)
    if not _isHarvestTool(itemComp.GetPlayerItem(0, itemComp.GetSelectSlotId(), True)):
        args["spawnResources"] = False


def deployerDrops(drop):
    tool = getattr(drop, "usedTool", drop.tool)
    return None if tool is None or _isHarvestTool(tool) else []


def registerHarvestTools(ctx):
    if ctx.hasCapability("copycat_material_harvest"):
        _blocks.difference_update(Copycats.SHAPES)
    listenServerEvent("ServerPlayerTryDestroyBlockEvent", _onTryDestroy)
    if ctx.hasCapability("deployer_block_drops"):
        for name in _blocks:
            ctx.ext.deployers.registerBlockDrops(name, deployerDrops)
