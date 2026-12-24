# -*- coding: utf-8 -*-

from ..CreateSDK.BlockEntities import BlockEntityFactory
from ..CreateSDK.ServerKinetics import ServerWorld
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Connectivity

compFactory = serverApi.GetEngineCompFactory()

_NEIGHBORS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))


def _blockNameAt(pos, dimensionId):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(pos, dimensionId) or {}).get("name", "")


def entityAt(pos, dimensionId, blockNames):
    world = ServerWorld()
    entity = world.getEntityByPos(pos, dimensionId)
    if entity is not None or not world.isParkedBlock(pos, dimensionId):
        return entity
    name = _blockNameAt(pos, dimensionId)
    if name not in blockNames:
        return None
    BlockEntityFactory.InitBlockEntityComponent(name, pos, dimensionId)
    return world.getEntityByPos(pos, dimensionId)


def isIntact(pos, dimensionId, blockName, record, recordAt):
    controller, axis, width, length = record
    for cell in [controller] if controller != pos else Connectivity.cellsOf(controller, axis, width, length):
        theirs = recordAt(cell)
        if theirs is not None:
            if theirs != record:
                return False
        elif compFactory.CreateChunkSource(levelId).CheckChunkState(dimensionId, cell) \
                and _blockNameAt(cell, dimensionId) != blockName:
            return False
    return True


def claimant(pos, recordAt):
    for delta in _NEIGHBORS:
        cell = Connectivity.offset(pos, delta)
        record = recordAt(cell)
        if record is not None and record[2] >= 1 and Connectivity.contains(record[0], record[1], record[2], record[3], pos):
            return cell
    return None
