# -*- coding: utf-8 -*-

import mod.server.extraServerApi as serverApi

from ...QuModLibs.Server import levelId
from .PlayerItems import giveItemToPlayer

compFactory = serverApi.GetEngineCompFactory()

DELAY = 0.1
_CREATIVE = 1
_INVENTORY = 0
_placing = [False]


def isPlacing():
    return _placing[0]


def placeLayerSoon(playerId, dimensionId, blockName, aux, cells, clickedCell, face, filled=()):
    slot = compFactory.CreateItem(playerId).GetSelectSlotId()
    compFactory.CreateGame(levelId).AddTimer(DELAY, _placeLayer, playerId, slot, dimensionId, blockName, aux,
                                             [tuple(pos) for pos in cells], tuple(clickedCell), face, frozenset(filled))


def _missingCells(blockInfo, dimensionId, blockName, cells, clickedCell, face, filled):
    names = {pos: (blockInfo.GetBlockNew(pos, dimensionId) or {}).get("name") for pos in cells + [clickedCell]}
    if names[clickedCell] != blockName:
        return []
    missing = [pos for pos in cells if names[pos] != blockName and names[pos] not in filled]
    return missing if all(blockInfo.MayPlace(blockName, pos, face, dimensionId) for pos in missing) else []


def _placeLayer(playerId, slot, dimensionId, blockName, aux, cells, clickedCell, face, filled):
    if playerId not in (serverApi.GetPlayerList() or ()):
        return
    blockInfo = compFactory.CreateBlockInfo(levelId)
    missing = _missingCells(blockInfo, dimensionId, blockName, cells, clickedCell, face, filled)
    if not missing:
        return
    creative = compFactory.CreateGame(levelId).GetPlayerGameType(playerId) == _CREATIVE
    hand = {}
    if not creative:
        itemComp = compFactory.CreateItem(playerId)
        hand = itemComp.GetPlayerItem(_INVENTORY, slot) or {}
        left = hand.get("count", 0) - len(missing)
        if hand.get("newItemName") != blockName or left < 0 or not itemComp.SetInvItemNum(slot, left):
            return
    failed = 0
    _placing[0] = True
    try:
        for pos in missing:
            if not blockInfo.SetBlockNew(pos, {"name": blockName, "aux": aux}, 0, dimensionId):
                failed += 1
    finally:
        _placing[0] = False
    if failed and not creative:
        giveItemToPlayer(playerId, dict(hand, count=failed), dimensionId)
