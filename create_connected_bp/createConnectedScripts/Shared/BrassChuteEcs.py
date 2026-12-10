# -*- coding: utf-8 -*-

from . import BrassChute


def registerBlocks(ext):
    from ..CreateSDK.ChuteFamily import addChute
    from ..CreateSDK.Config import CreateBlockBehaviours, CreateBlockInitComponent

    ext.registerBlock(BrassChute.BRASS_CHUTE, components=list(CreateBlockInitComponent[BrassChute.MAIN_CHUTE]),
                      behaviours=list(CreateBlockBehaviours.get(BrassChute.MAIN_CHUTE, ())))
    addChute(BrassChute.BRASS_CHUTE, BrassChute.EXTRACTION_AMOUNT, BrassChute.CASING)
