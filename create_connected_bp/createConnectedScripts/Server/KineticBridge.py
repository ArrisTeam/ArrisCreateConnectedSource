# -*- coding: utf-8 -*-

from ..CreateSDK.ContraptionStorage import registerSnapshotRestore
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.KineticPlacement import (DirectionalKineticPlacement, VANILLA_REPLACEABLE_BLOCKS, _getNearestLookingDirection,
                                          _getPreferredFacing, facingToAux, getBlockStatesFromAux, isPlayerSneaking)
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.RemovalGuards import isGuardedRemoval, isSourceSnapshotLocked
from ..CreateSDK.ServerInteractions import _handleWrenchRemove
from ..CreateSDK.ServerKinetics import ServerWorld
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import KineticBridge
from ..Shared.KineticBridgeEcs import registerBlocks, registerPaletteBlockPoses, registerValueBoxes
from . import NetworkPresence
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

BRIDGE_PRIORITY = 525
DESTINATION_PRIORITY = 526
AIR = {"name": "minecraft:air"}
CREATIVE_BREAK_TICKS = 2
RETURN_TICKS = 200

_creativeBreaks = {}
_tearing = set()
_returning = {}


def _blockAt(pos, dimensionId):
    return compFactory.CreateBlockInfo(levelId).GetBlockNew(tuple(pos), dimensionId)


def _setBlock(pos, dimensionId, block, oldBlockHandling):
    compFactory.CreateBlockInfo(levelId).SetBlockNew(tuple(pos), block, oldBlockHandling, dimensionId)


def _facingOfStates(states):
    face = (states or {}).get("minecraft:facing_direction")
    return KineticBridge.FACE_NAMES.index(face) if face in KineticBridge.FACE_NAMES else None


def blockFacing(pos, dimensionId):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(tuple(pos), dimensionId)
    return _facingOfStates(states)


def _isPart(pos, dimensionId, name, facing):
    block = _blockAt(pos, dimensionId)
    return bool(block) and block.get("name") == name and blockFacing(pos, dimensionId) == facing


def _replaceable(block):
    name = (block or {}).get("name", "")
    return name in ("minecraft:air", "minecraft:water", "minecraft:flowing_water") or name in VANILLA_REPLACEABLE_BLOCKS


class CreateConnectedKineticBridgePlacement(DirectionalKineticPlacement):
    BLOCK_ID = KineticBridge.BRIDGE

    def onPlace(self, args):
        pos, dimensionId = (args["x"], args["y"], args["z"]), args["dimensionId"]
        preferred = _getPreferredFacing(pos, dimensionId, compFactory.CreateBlockInfo(levelId))
        facing = KineticBridge.placementFacing(KineticBridge.FACE_NAMES.index(preferred) if preferred else None,
                                               int(_getNearestLookingDirection(args)), isPlayerSneaking(args))
        if not _replaceable(_blockAt(KineticBridge.destinationOf(pos, facing), dimensionId)):
            args["cancel"] = True
            playerId = args.get("entityId") or args.get("playerId")
            if playerId in serverApi.GetPlayerList():
                compFactory.CreateGame(levelId).SetOneTipMessage(playerId, KineticBridge.NOT_ENOUGH_SPACE)
            return
        args["auxData"] = facingToAux(self.BLOCK_ID, KineticBridge.FACE_NAMES[facing])


def _ensureDestination(pos, dimensionId):
    facing = blockFacing(pos, dimensionId)
    if facing is None:
        return
    destinationPos = KineticBridge.destinationOf(pos, facing)
    block = _blockAt(destinationPos, dimensionId)
    if not block:
        return
    if block.get("name") == KineticBridge.DESTINATION and blockFacing(destinationPos, dimensionId) == facing:
        return
    if not _replaceable(block):
        _setBlock(pos, dimensionId, AIR, 1)
        return
    aux = facingToAux(KineticBridge.DESTINATION, KineticBridge.FACE_NAMES[facing])
    _setBlock(destinationPos, dimensionId, {"name": KineticBridge.DESTINATION, "aux": aux}, 0)


def _applyStress(entity, force=False):
    comp = entity.getComponent(KineticBridge.COMPONENT)
    consumer = entity.getComponent("StressConsumerComponent")
    multiplier = KineticBridge.stressMultiplier(comp.setting)
    if consumer is not None and (force or consumer.baseStress != multiplier):
        consumer.baseStress = multiplier
        ServerWorld().notify("consumer:reactivate", entity.id)


def _onRestored(entity, _comp, _snapshot):
    _applyStress(entity, force=True)


def _onDestinationRestored(entity, _comp, _snapshot):
    facing, bridge = _bridgeOf(entity)
    if bridge is None:
        _setOutput(entity, 0.0, 0.0, force=True)
    else:
        _setOutput(entity, KineticBridge.generatedSpeed(_speedOf(bridge), facing), _multiplierOf(bridge), force=True)


class _MountedDestination(object):

    def canBeDisabledVia(self, _ctx):
        return None

    def stopMoving(self, ctx):
        if ctx.stopReason == "disassemble":
            ctx._snap.update(name=AIR["name"], aux=0)


def setSetting(blockPos, dimensionId, value):
    entity = ServerWorld().getEntityByPos(tuple(blockPos), dimensionId)
    comp = entity.getComponent(KineticBridge.COMPONENT) if entity else None
    if comp is None:
        return False
    value = max(0, min(KineticBridge.MAX_SETTING, int(value)))
    if comp.setting == value:
        return False
    comp.setting = value
    _applyStress(entity)
    return True


def wrenchDestination(entity, playerId):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    facing = blockFacing(pos, dimensionId)
    if facing is None:
        return False
    sourcePos = KineticBridge.sourceOf(pos, facing)
    if not _isPart(sourcePos, dimensionId, KineticBridge.BRIDGE, facing):
        return False
    return bool(_handleWrenchRemove(playerId, sourcePos, dimensionId))


def _speedOf(entity):
    network = entity.getComponent("NetworkComponent")
    return network.getSpeed() if network is not None else 0.0


def _watchReturning():
    for entityId, entry in list(_returning.items()):
        entry[1] -= 1
        entry[2] = entry[2] or _speedOf(entry[0]) != 0
        if entry[2] and entry[1] <= 0:
            del _returning[entityId]


def _awaitsNetwork(bridge):
    entry = _returning.get(bridge.id)
    if entry is None or (entry[2] and not bridge.getComponent("NetworkComponent").overStressed):
        return False
    return NetworkPresence.isAwaited(bridge)


def _bridgeOf(destination):
    facing = destination.getComponent(KineticBridge.DESTINATION_COMPONENT).facing
    if facing < 0:
        return facing, None
    bridge = ServerWorld().getEntityByPos(KineticBridge.sourceOf(tuple(destination.blockPos), facing), destination.dimensionId)
    comp = bridge.getComponent(KineticBridge.COMPONENT) if bridge else None
    return facing, bridge if comp is not None and comp.facing == facing else None


def _multiplierOf(bridge):
    return KineticBridge.stressMultiplier(bridge.getComponent(KineticBridge.COMPONENT).setting)


def _setOutput(destination, generated, capacity, force=False):
    producer = destination.getComponent("StressProducerComponent")
    if not force and producer.generatedSpeed == generated and producer.baseStress == capacity:
        return
    producer.generatedSpeed = generated
    producer.baseStress = capacity
    producer.reActivateSource = True
    ServerWorld().notify("generating:reactivate", destination.id)


def _driveDestination(entity):
    facing, bridge = _bridgeOf(entity)
    if facing < 0:
        return
    if bridge is None:
        pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
        if _orphaned(pos, dimensionId, facing):
            _setBlock(pos, dimensionId, AIR, 0)
        return
    speed, current = _speedOf(bridge), entity.getComponent("StressProducerComponent").generatedSpeed
    if not speed and current and _awaitsNetwork(bridge):
        generated = current
    else:
        generated = KineticBridge.generatedSpeed(speed, facing)
    _setOutput(entity, generated, _multiplierOf(bridge))


def _orphaned(pos, dimensionId, facing):
    sourcePos = KineticBridge.sourceOf(pos, facing)
    if not _blockAt(sourcePos, dimensionId) or ServerWorld().isParkedBlock(sourcePos, dimensionId):
        return False
    return not _isPart(sourcePos, dimensionId, KineticBridge.BRIDGE, facing)


def _registerSystems():
    @registerSystem("ServerWorld", priority=BRIDGE_PRIORITY)
    class CreateConnectedKineticBridgeSystem(System):
        requiredComponents = [KineticBridge.COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateConnectedKineticBridgeSystem, self).onEntityAdded(entity)
            pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
            facing = blockFacing(pos, dimensionId)
            entity.getComponent(KineticBridge.COMPONENT).facing = -1 if facing is None else facing
            _returning[entity.id] = [entity, RETURN_TICKS, False]
            _applyStress(entity)
            ServerWorld().scheduleTick(pos, dimensionId, 1, _ensureDestination)

        def onEntityRemoved(self, entity):
            _returning.pop(entity.id, None)
            super(CreateConnectedKineticBridgeSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _returning.pop(entity.id, None)
            super(CreateConnectedKineticBridgeSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            if _returning:
                _watchReturning()

    @registerSystem("ServerWorld", priority=DESTINATION_PRIORITY)
    class CreateConnectedKineticBridgeDestinationSystem(System):
        requiredComponents = [KineticBridge.DESTINATION_COMPONENT, "StressProducerComponent"]

        def onEntityAdded(self, entity):
            super(CreateConnectedKineticBridgeDestinationSystem, self).onEntityAdded(entity)
            facing = blockFacing(tuple(entity.blockPos), entity.dimensionId)
            entity.getComponent(KineticBridge.DESTINATION_COMPONENT).facing = -1 if facing is None else facing

        def update(self, dt=0):
            for entity in list(self._matchedEntities):
                if entity.active:
                    _driveDestination(entity)
            for key, ticks in list(_creativeBreaks.items()):
                if ticks <= 1:
                    _creativeBreaks.pop(key, None)
                else:
                    _creativeBreaks[key] = ticks - 1


def _onTryDestroy(args):
    if args.get("cancel") or args.get("fullName") != KineticBridge.DESTINATION:
        return
    playerId = args.get("playerId")
    if playerId and compFactory.CreateGame(levelId).GetPlayerGameType(playerId) == serverApi.GetMinecraftEnum().GameType.Creative:
        _creativeBreaks[(args["dimensionId"], (args["x"], args["y"], args["z"]))] = CREATIVE_BREAK_TICKS


def _clearPart(pos, dimensionId, oldBlockHandling):
    key = (dimensionId, tuple(pos))
    _tearing.add(key)
    try:
        _setBlock(pos, dimensionId, AIR, oldBlockHandling)
    finally:
        _tearing.discard(key)


def _onBlockRemove(args):
    name = args.get("fullName", "")
    if name not in (KineticBridge.BRIDGE, KineticBridge.DESTINATION):
        return
    pos, dimensionId = (args["x"], args["y"], args["z"]), args["dimension"]
    if (dimensionId, pos) in _tearing or isGuardedRemoval(pos, dimensionId) or isSourceSnapshotLocked(pos, dimensionId):
        return
    facing = _facingOfStates(getBlockStatesFromAux(name, args.get("auxValue", 0)))
    if facing is None:
        return
    if name == KineticBridge.BRIDGE:
        destinationPos = KineticBridge.destinationOf(pos, facing)
        if _isPart(destinationPos, dimensionId, KineticBridge.DESTINATION, facing):
            _clearPart(destinationPos, dimensionId, 0)
        return
    sourcePos = KineticBridge.sourceOf(pos, facing)
    if _isPart(sourcePos, dimensionId, KineticBridge.BRIDGE, facing):
        creative = _creativeBreaks.pop((dimensionId, pos), None) is not None
        _clearPart(sourcePos, dimensionId, 0 if creative else 1)


def registerKineticBridge(ctx):
    ext = ctx.ext
    registerBlocks(ext)
    registerValueBoxes(ext)
    registerPaletteBlockPoses(ctx)
    registerSnapshotRestore(KineticBridge.COMPONENT, _onRestored)
    registerSnapshotRestore(KineticBridge.DESTINATION_COMPONENT, _onDestinationRestored)
    _registerSystems()
    if ctx.hasCapability("brittle_blocks"):
        ext.registerBrittleBlock(KineticBridge.BRIDGE)
    if ctx.hasCapability("contraption_actors"):
        if not ext.contraptions.registerActor(KineticBridge.DESTINATION, _MountedDestination()).get("ok"):
            diagnostic("kinetic bridge destination not registered as a contraption actor")
    if ctx.hasCapability("schematic_block_rules"):
        if not ext.schematic.registerTechnicalBlocks([KineticBridge.DESTINATION]):
            diagnostic("kinetic bridge destination not registered as a technical block")
    listenServerEvent("ServerPlayerTryDestroyBlockEvent", _onTryDestroy)
    listenServerEvent("BlockRemoveServerEvent", _onBlockRemove)
