# -*- coding: utf-8 -*-

from ..Shared.CrossConnectorsEcs import registerBlocks


def registerCrossConnectorsClient(ctx):
    registerBlocks(ctx.ext)
