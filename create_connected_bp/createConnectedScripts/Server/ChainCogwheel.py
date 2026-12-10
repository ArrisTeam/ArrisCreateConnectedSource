# -*- coding: utf-8 -*-

from ..CreateSDK.ServerPlacements import EncasedChainDrivePlacement
from ..Shared.ChainCogwheel import ENCASED_CHAIN_COGWHEEL, registerBlocks


class EncasedChainCogwheelPlacement(EncasedChainDrivePlacement):
    BLOCK_ID = ENCASED_CHAIN_COGWHEEL


def registerChainCogwheel(ctx):
    registerBlocks(ctx.ext)
