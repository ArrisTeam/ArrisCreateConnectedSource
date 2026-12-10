# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..Shared.RedstoneConsumers import ALL_CONSUMER_BLOCKS


def registerRedstoneConsumers(ctx):
    for name in sorted(ALL_CONSUMER_BLOCKS):
        result = ctx.ext.redstone.registerConsumerBlock(name)
        if not (result or {}).get("ok"):
            diagnostic("redstone consumer %s not registered: %s" % (name, (result or {}).get("error")))
