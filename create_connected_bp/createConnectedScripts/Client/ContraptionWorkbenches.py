# -*- coding: utf-8 -*-

from ..CreateSDK.ContraptionWorkbenchesClient import VANILLA_SCREENS, register
from ..Shared import ContraptionWorkbenches


def registerContraptionWorkbenchesClient(ctx):
    if VANILLA_SCREENS:
        register(list(ContraptionWorkbenches.BLOCKS))
