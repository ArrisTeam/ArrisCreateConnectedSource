# -*- coding: utf-8 -*-

from ...QuModLibs.Server import Call, levelId, serverApi

compFactory = serverApi.GetEngineCompFactory()

_HEARING_RADIUS = 16.0
_PARTICLE_RANGE = 64.0


def listenersNear(pos, dimensionId, radius):
    limitSq = float(radius) * float(radius)
    found = []
    for playerId in serverApi.GetPlayerList() or ():
        if dimensionId is not None and compFactory.CreateDimension(playerId).GetEntityDimensionId() != dimensionId:
            continue
        playerPos = compFactory.CreatePos(playerId).GetFootPos()
        if not playerPos:
            continue
        dx = playerPos[0] - pos[0]
        dy = playerPos[1] - pos[1]
        dz = playerPos[2] - pos[2]
        if dx * dx + dy * dy + dz * dz <= limitSq:
            found.append(playerId)
    return found


def playWorldSound(sound, pos, dimensionId, volume=1.0, pitch=1.0):
    x, y, z = pos
    command = "playsound {} @s {} {} {} {} {} 0".format(sound, x, y, z, volume, pitch)
    commandComp = compFactory.CreateCommand(levelId)
    for playerId in listenersNear(pos, dimensionId, _HEARING_RADIUS * max(1.0, float(volume))):
        commandComp.SetCommand(command, playerId)


def _nearest(players, pos):
    best, bestSq = None, None
    for playerId in players:
        playerPos = compFactory.CreatePos(playerId).GetFootPos()
        if not playerPos:
            continue
        distSq = sum((playerPos[i] - pos[i]) ** 2 for i in range(3))
        if bestSq is None or distSq < bestSq:
            best, bestSq = playerId, distSq
    return best


def particleAt(dimensionId, pos, effect, radius=_PARTICLE_RANGE):
    executor = _nearest(listenersNear(pos, dimensionId, radius), pos)
    if executor is None:
        return False
    command = "particle {} {:.3f} {:.3f} {:.3f}".format(effect, pos[0], pos[1], pos[2])
    return bool(compFactory.CreateCommand(levelId).SetCommand(command, executor))


def callNearby(dimensionId, pos, api, payload, radius=_PARTICLE_RANGE):
    players = listenersNear(pos, dimensionId, radius)
    for playerId in players:
        Call(playerId, api, payload)
    return len(players)


def blockDestroyParticle(dimensionId, pos, blockName, auxValue=0, exact=False):
    payload = {"blockName": blockName, "auxValue": auxValue, "posX": pos[0], "posY": pos[1], "posZ": pos[2]}
    if exact:
        payload["exact"] = True
    return callNearby(dimensionId, pos, "playBlockDestroyParticle", payload)
