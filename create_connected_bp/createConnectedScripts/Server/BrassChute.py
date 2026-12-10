# -*- coding: utf-8 -*-

from ..CreateSDK.ServerPlacements import ChutePlacement
from ..Shared import BrassChute
from ..Shared.BrassChuteEcs import registerBlocks


class CreateConnectedBrassChutePlacement(ChutePlacement):
    BLOCK_ID = BrassChute.BRASS_CHUTE


def registerBrassChute(ctx):
    registerBlocks(ctx.ext)
