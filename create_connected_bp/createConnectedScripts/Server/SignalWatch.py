# -*- coding: utf-8 -*-

from ..CreateSDK.ContraptionStorage import isRestoringContraptionBlock, registerSnapshotRestore
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerRedstone import follow, refresh, watch, wouldReceive
from ..QuModLibs.Server import levelId, serverApi
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

_watched = {}


def watchState(blockName, state, apply, whenPowered=True, placed=True):
    def stored(pos, dimensionId):
        states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId)
        return bool(states.get(state)) == whenPowered if states else None

    _watch(blockName, stored, apply, placed)


def watchComponent(blockName, componentName, apply):
    def stored(pos, dimensionId):
        entity = ServerWorld().getEntityByPos(pos, dimensionId)
        comp = entity.getComponent(componentName) if entity is not None else None
        return None if comp is None else bool(comp.powered)

    _watch(blockName, stored, apply, True)
    registerSnapshotRestore(componentName, lambda entity, _comp, _snapshot: recheck(entity))


def _watch(blockName, stored, apply, placed):
    if not _watched:
        listenServerEvent("ServerPlaceBlockEntityEvent", _onPlaced)
        if not follow:
            listenServerEvent("BlockStrengthChangedServerEvent", _onStrengthChanged)
    _watched[blockName] = (stored, apply, placed)
    if follow:
        follow((blockName,), stored, apply)


def recheck(entity):
    if follow:
        refresh(tuple(entity.blockPos), entity.dimensionId)


def received(entity, recorded):
    strength = compFactory.CreateRedStone(levelId).GetStrength(tuple(entity.blockPos), entity.dimensionId)
    if strength is None or strength < 0:
        return None
    return strength > 0 or bool(recorded)


def beforeWrite(pos, dimensionId):
    if watch:
        watch(pos, dimensionId)


def powerWhenPlaced(pos, dimensionId):
    strength = compFactory.CreateRedStone(levelId).GetStrength(pos, dimensionId) or 0
    return strength > 0 or bool(wouldReceive and wouldReceive(pos, dimensionId))


def _align(blockName, pos, dimensionId, powered):
    stored, apply, _placed = _watched[blockName]
    recorded = stored(pos, dimensionId)
    if recorded is not None and recorded != powered:
        apply(pos, dimensionId, powered)


def _onPlaced(args):
    entry = _watched.get(args.get("blockName", ""))
    if entry is not None and entry[2] and not isRestoringContraptionBlock():
        pos, dimensionId = (args["posX"], args["posY"], args["posZ"]), args["dimension"]
        _align(args["blockName"], pos, dimensionId, powerWhenPlaced(pos, dimensionId))


def _onStrengthChanged(args):
    old, new = args["oldStrength"] or 0, args["newStrength"] or 0
    if args.get("blockName", "") in _watched and (old or new):
        _align(args["blockName"], (args["posX"], args["posY"], args["posZ"]), args["dimensionId"], new > 0)
