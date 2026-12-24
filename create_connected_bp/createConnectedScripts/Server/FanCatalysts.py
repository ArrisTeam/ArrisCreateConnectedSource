# -*- coding: utf-8 -*-

from ..CreateSDK import Presence
from ..CreateSDK.Log import diagnostic
from ..Shared.FanCatalysts import ALL_CATALYSTS, ENRICHED, ENRICHED_FAN_CATALYST, ENRICHED_RECIPE, PROCESSING_TYPES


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
    Presence.whenDecided("server", lambda _mode: _settleEnriched(ctx))


def _settleEnriched(ctx):
    if ctx.hasCapability("fan_extension_catalysts") and ctx.ext.fans.isTypeRegistered(ENRICHED):
        _report(ENRICHED_FAN_CATALYST, ctx.ext.fans.addCatalyst(ENRICHED, ENRICHED_FAN_CATALYST))
    else:
        ctx.ext.recipes.removeRecipe(ENRICHED_RECIPE)
