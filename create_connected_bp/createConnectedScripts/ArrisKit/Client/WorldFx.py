# -*- coding: utf-8 -*-

from ...QuModLibs.Client import AllowCall, clientApi, levelId

compFactory = clientApi.GetEngineCompFactory()


@AllowCall
def playBlockDestroyParticle(args):
    blockName = args.get("blockName", "")
    auxValue = args.get("auxValue", 0)
    if args.get("exact"):
        blockPos = (args["posX"], args["posY"], args["posZ"])
    else:
        blockPos = (args["posX"] + 0.5, args["posY"] + 0.5, args["posZ"] + 0.5)
    compFactory.CreateBlockInfo(levelId).AddTerrainDestroyParticleEffect(blockName, auxValue, blockPos)
    compFactory.CreateGame(levelId).AddTimer(
        0.1,
        lambda: compFactory.CreateBlockInfo(levelId).RemoveTerrainDestroyParticleEffect(blockName, auxValue, blockPos),
    )
