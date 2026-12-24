# -*- coding: utf-8 -*-

from ..CreateSDK.FluidTankUse import checkCooldown
from ..CreateSDK.LinkedTransmitterServer import acceptUse


class _Press(object):
    blockPos, dimensionId = (0, 0, 0), 0

    def __init__(self, ctx):
        self.playerId, self.deployer = ctx.playerId, ctx.deployer


def claimPress(ctx, name, cell=None):
    if acceptUse:
        return acceptUse(_Press(ctx), name)
    return bool(ctx.deployer) or checkCooldown(ctx.playerId, tuple(cell or ctx.blockPos))
