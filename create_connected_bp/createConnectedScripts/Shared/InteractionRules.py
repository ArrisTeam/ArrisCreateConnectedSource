# -*- coding: utf-8 -*-

from ..CreateSDK.BuildPermission import addShaftUseBlocks
from ..CreateSDK.ItemUseOverrides import addItemUseOverrideBlocks
from . import CrankWheel, CrossConnectors, LinkedTransmitters


def registerInteractionRules(ctx):
    if ctx.hasCapability("item_use_override_blocks"):
        addItemUseOverrideBlocks(sorted(CrankWheel.WHEELS) + sorted(LinkedTransmitters.BLOCKS))
    if ctx.hasCapability("build_gated_use_blocks"):
        addShaftUseBlocks([CrossConnectors.CROSS_CONNECTOR])
