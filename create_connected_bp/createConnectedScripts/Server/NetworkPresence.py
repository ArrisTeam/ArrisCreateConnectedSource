# -*- coding: utf-8 -*-

from ..CreateSDK.KineticPresence import isNetworkComplete
from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld
from ..Shared import KineticBridge

ASK_INTERVAL = 10


def isAwaited(entity):
    if not isNetworkComplete:
        return False
    wait = getattr(entity, "_ccAskTicks", 0)
    if wait > 0:
        entity._ccAskTicks = wait - 1
        return True
    if _isComplete(entity):
        return False
    entity._ccAskTicks = ASK_INTERVAL - 1
    return True


def _isComplete(entity):
    waiting, seen = [entity], set()
    while waiting:
        current = waiting.pop()
        if not isNetworkComplete(current):
            return False
        for destination, bridge in _bridgesInto(current):
            if destination.id in seen:
                continue
            seen.add(destination.id)
            if not _followsSource(destination, bridge):
                return False
            waiting.append(bridge)
    return True


def _bridgesInto(entity):
    world, found = ServerWorld(), []
    destinations = world.getEntitiesWithComponent(KineticBridge.DESTINATION_COMPONENT)
    if not destinations:
        return found
    networkId = entity.getComponent("NetworkComponent").networkId
    connected = _connected(world, entity) if networkId is None else ()
    for destination in destinations:
        if networkId is None:
            if destination not in connected:
                continue
        elif destination.getComponent("NetworkComponent").networkId != networkId:
            continue
        facing = destination.getComponent(KineticBridge.DESTINATION_COMPONENT).facing
        bridge = world.getEntityByPos(KineticBridge.sourceOf(tuple(destination.blockPos), facing),
                                      destination.dimensionId) if facing >= 0 else None
        if bridge is not None and bridge.getComponent(KineticBridge.COMPONENT) is not None:
            found.append((destination, bridge))
    return found


def _connected(world, entity):
    propagator = world.getSystem(KineticConnectSystem).getPropagator()
    seen, waiting = {entity}, [entity]
    while waiting:
        for neighbour, _forward, _reverse in propagator.connectedNeighbours(waiting.pop()):
            if neighbour not in seen:
                seen.add(neighbour)
                waiting.append(neighbour)
    return seen


def _followsSource(destination, bridge):
    facing = destination.getComponent(KineticBridge.DESTINATION_COMPONENT).facing
    wanted = KineticBridge.generatedSpeed(bridge.getComponent("NetworkComponent").getSpeed(), facing)
    return destination.getComponent("StressProducerComponent").generatedSpeed == wanted
