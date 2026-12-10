# -*- coding: utf-8 -*-

from ..CreateSDK.ClientPlacements import EncasedCogwheelPlacement
from ..Shared.ChainCogwheel import ENCASED_CHAIN_COGWHEEL, registerBlocks


class EncasedChainCogwheelPose(EncasedCogwheelPlacement):
    BLOCK_ID = ENCASED_CHAIN_COGWHEEL


def registerChainCogwheelClient(ctx):
    registerBlocks(ctx.ext)
