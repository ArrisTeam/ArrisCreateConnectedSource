# -*- coding: utf-8 -*-

from ..CreateSDK import Presence
from ..CreateSDK.FanVisuals import PROCESSING_COLOR_CONFIG
from ..QuModLibs.Client import clientApi
from ..Shared.FanCatalysts import ENRICHED, ENRICHED_FAN_CATALYST

JEI_API = "arrisJeiScripts.api.jei"


def registerFanCatalystsClient(_ctx):
    Presence.whenDecided("client", _hideEnriched)


def _hideEnriched(_mode):
    if ENRICHED in PROCESSING_COLOR_CONFIG:
        return
    jei = clientApi.ImportModule(JEI_API)
    if jei is not None:
        jei.JeiRecipeRegistry.getInstance().addForceHiddenItems([ENRICHED_FAN_CATALYST])
