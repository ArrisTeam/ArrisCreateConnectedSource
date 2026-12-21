# -*- coding: utf-8 -*-

import time as _timeModule

_CLEANUP_INTERVAL = 10.0
_DEFAULT_COOLDOWN = 0.2

_cdCurrent = {}
_cdPrev = {}
_lastSwap = [0.0]


def checkCooldown(playerId, scope, cooldown=_DEFAULT_COOLDOWN):
    global _cdCurrent, _cdPrev
    now = _timeModule.time()
    if now - _lastSwap[0] > _CLEANUP_INTERVAL:
        _cdPrev = _cdCurrent
        _cdCurrent = {}
        _lastSwap[0] = now
    key = (playerId, scope)
    lastTime = _cdCurrent.get(key)
    if lastTime is None:
        lastTime = _cdPrev.get(key, 0)
    if now - lastTime < cooldown:
        return False
    _cdCurrent[key] = now
    return True


def clearCooldown(playerId, scope):
    key = (playerId, scope)
    _cdCurrent.pop(key, None)
    _cdPrev.pop(key, None)
