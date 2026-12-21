# -*- coding: utf-8 -*-

from ...QuModLibs.Client import Call, clientApi, playerId

compFactory = clientApi.GetEngineCompFactory()

_WALK_STATE_SNEAK = clientApi.GetMinecraftEnum().WalkState.Sneak

_lastSent = None
_shiftKeyHeld = False


def isSneaking():
    playerComp = compFactory.CreatePlayer(playerId)
    return bool(playerComp and playerComp.isSneaking())


def isShifting():
    return _shiftKeyHeld or isSneaking()


def syncNow():
    global _shiftKeyHeld, _lastSent
    _shiftKeyHeld = clientApi.GetWalkState() == _WALK_STATE_SNEAK
    if _shiftKeyHeld != _lastSent:
        _lastSent = _shiftKeyHeld
        Call("syncShiftKey", _shiftKeyHeld)
    return isShifting()


def tick():
    syncNow()
