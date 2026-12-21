# -*- coding: utf-8 -*-

from ...QuModLibs.Client import clientApi, levelId

compFactory = clientApi.GetEngineCompFactory()


def readExData(blockPos):
    if compFactory is None:
        return None
    rawNbt = compFactory.CreateBlockInfo(levelId).GetBlockEntityData(blockPos)
    if not isinstance(rawNbt, dict):
        return None
    exData = rawNbt.get("exData")
    return exData if isinstance(exData, dict) else None
