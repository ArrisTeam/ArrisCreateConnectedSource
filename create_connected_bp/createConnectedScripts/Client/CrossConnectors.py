# -*- coding: utf-8 -*-

from ..Shared.CrossConnectorsEcs import registerBlocks, registerPickBoxes


def registerCrossConnectorsClient(ctx):
    registerBlocks(ctx.ext)
    if ctx.hasCapability("pick_boxes"):
        registerPickBoxes("client")
