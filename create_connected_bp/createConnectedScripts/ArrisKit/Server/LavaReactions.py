# -*- coding: utf-8 -*-

from ...QuModLibs.Server import Listen, levelId, serverApi
from .. import LavaRules as Rules

compFactory = serverApi.GetEngineCompFactory()
_blockInfo = compFactory.CreateBlockInfo(levelId)

_CHECK_DELAY = 0.05

_pending = {}
_placed = set()
_scheduled = [False]

Listening = {name: bool(_blockInfo.ListenOnBlockRemoveEvent(name, True)) for name in Rules.LAVA_BLOCKS}


def registerLavaInteraction(fluid, sourceResult, flowingResult):
    Rules.LAVA_INTERACTIONS[fluid] = (sourceResult, flowingResult)
    for name in Rules.liquidBlocksOf(fluid):
        if not Listening.get(name):
            Listening[name] = bool(_blockInfo.ListenOnBlockRemoveEvent(name, True))
    return all(Listening[name] for name in Rules.liquidBlocksOf(fluid))


def _nameAt(pos, dimensionId):
    blockDict = _blockInfo.GetBlockNew(pos, dimensionId)
    return (blockDict or {}).get("name") or "minecraft:air"


def _schedule():
    if not _scheduled[0]:
        _scheduled[0] = True
        compFactory.CreateGame(levelId).AddTimer(_CHECK_DELAY, _flush)


def _flush():
    _scheduled[0] = False
    cells = list(_pending.items())
    _pending.clear()
    skip = set(_placed)
    _placed.clear()
    for key, kind in cells:
        if key in skip:
            continue
        x, y, z, dimensionId = key
        pos = (x, y, z)
        cell = _nameAt(pos, dimensionId)
        above = _nameAt((x, y + 1, z), dimensionId) if kind == Rules.KIND_FLUID else None
        isSource = Rules.solidified(kind, cell, above)
        if isSource is None:
            continue
        result = Rules.reactionResult(
            lambda dx, dy, dz: _nameAt((x + dx, y + dy, z + dz), dimensionId), isSource)
        if result and result != cell:
            _blockInfo.SetBlockNew(pos, {"name": result, "aux": 0}, 0, dimensionId)


@Listen("BlockRemoveServerEvent")
def _onLavaOrFluidRemoved(args):
    kind = Rules.removalKind(args.get("fullName"))
    if kind is None:
        return
    _pending[(args["x"], args["y"], args["z"], args["dimension"])] = kind
    _schedule()


@Listen("EntityPlaceBlockAfterServerEvent")
def _onSolidPlaced(args):
    if args.get("fullName") not in Rules.SOLID_RESULTS:
        return
    _placed.add((args["x"], args["y"], args["z"], args.get("dimensionId", 0)))
    _schedule()
