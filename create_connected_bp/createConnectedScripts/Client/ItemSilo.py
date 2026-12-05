# -*- coding: utf-8 -*-

from ..Shared.ItemSiloEcs import registerBlocks


def registerItemSiloClient(ctx):
    registerBlocks(ctx.ext)
