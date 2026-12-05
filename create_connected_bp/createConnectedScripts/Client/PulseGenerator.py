# -*- coding: utf-8 -*-

from ..CreateSDK.ClientScreens import registerItemPass
from ..Shared import PulseGenerator
from ..Shared.PulseGeneratorEcs import registerBlocks


def _passesToItem(_itemName, sneaking, _hit):
    return bool(sneaking)


def registerPulseGeneratorClient(ctx):
    registerBlocks(ctx.ext)
    registerItemPass(PulseGenerator.BLOCK, _passesToItem)
