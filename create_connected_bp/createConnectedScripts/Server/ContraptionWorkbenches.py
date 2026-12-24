# -*- coding: utf-8 -*-

from ..CreateSDK.ContraptionWorkbenches import VANILLA_SCREENS, handlerOf, register
from ..Shared import ContraptionWorkbenches


def registerContraptionWorkbenches(ctx):
    if not VANILLA_SCREENS:
        return
    names = [name for name in ContraptionWorkbenches.BLOCKS if handlerOf(name) is None]
    if names:
        from .ContraptionScreens import openScreen

        register(names, openScreen)
