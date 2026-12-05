# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..Shared.FanCatalysts import ALL_CATALYSTS, PROCESSING_TYPES


def _report(what, result):
    if not (result or {}).get("ok"):
        diagnostic("fan catalyst %s not registered: %s" % (what, (result or {}).get("error")))


def registerFanCatalysts(ctx):
    fans = ctx.ext.fans
    if ctx.hasCapability("fan_transparent_blocks"):
        for name in ALL_CATALYSTS:
            _report(name, fans.addTransparentBlock(name))
    for name, kind in sorted(PROCESSING_TYPES.items()):
        _report(name, fans.addCatalyst(kind, name))
