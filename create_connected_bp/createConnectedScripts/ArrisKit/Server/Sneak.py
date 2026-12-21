# -*- coding: utf-8 -*-

from ...QuModLibs.Server import AllowCall, InjectHttpPlayerId, Listen, serverApi

compFactory = serverApi.GetEngineCompFactory()

_shiftKeyPlayers = set()


@AllowCall
@InjectHttpPlayerId
def syncShiftKey(playerId, held):
    if held:
        _shiftKeyPlayers.add(playerId)
    else:
        _shiftKeyPlayers.discard(playerId)


def isShiftKeyHeld(playerId):
    return playerId in _shiftKeyPlayers


def isSneaking(playerId):
    if not playerId:
        return False
    playerComp = compFactory.CreatePlayer(playerId)
    return bool(playerComp and playerComp.isSneaking())


def isShifting(playerId):
    if not playerId:
        return False
    if playerId in _shiftKeyPlayers:
        return True
    return isSneaking(playerId)


@Listen("DelServerPlayerEvent")
def _onPlayerLeave(args):
    playerId = (args or {}).get("id")
    if playerId:
        _shiftKeyPlayers.discard(playerId)
