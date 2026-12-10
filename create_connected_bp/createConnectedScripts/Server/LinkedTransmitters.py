# -*- coding: utf-8 -*-

from ..CreateSDK.AnalogLeverServer import _analogLeverUse
from ..CreateSDK.ItemData import deserializeItemDict, serializeItemDict
from ..CreateSDK.LinkedTransmitterServer import (_frequencyItem, _isCreativeMode, _playWrenchRemoveSound, _spend,
                                                 breakIfUnsupported, giveItemToPlayer, isAxe, playControllerPutSound,
                                                 playControllerTakeSound, playWorldSound)
from ..CreateSDK.ContraptionAttach import registerFaceAttachedBlock
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Faces import faceAttachedTurn
from ..CreateSDK.FrequencyHolders import server as frequencyHolders
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerInteractions import onBlock
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerPlacements import getAuxFromBlockStates
from ..CreateSDK.ServerRedstone import getBlockStates, writeStates
from ..CreateSDK.WorldEffects import blockDestroyParticle, particleAt, playBlockBreakSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import LinkedTransmitters as Rules
from ..Shared.LinkedTransmittersEcs import registerBlocks
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 535
ANALOG_COMPONENT = "AnalogLeverComponent"
CONVERT_PRIORITY = 10
WRENCH = "create:wrench"
LINKED_CONTROLLER = "create:linked_controller"
HONEYCOMB = "minecraft:honeycomb"
ADD_ITEM_SOUND = "block.itemframe.add_item"
WAX_ON = ("copper.wax.on", "create:copper_wax_on")
WAX_OFF = ("copper.wax.off", "create:copper_wax_off")
_GAME_TYPE = serverApi.GetMinecraftEnum().GameType
_ITEM_POS = serverApi.GetMinecraftEnum().ItemPosType

_handles = {}
_ext = []


def _key(pos, dimensionId):
    return tuple(int(v) for v in pos), dimensionId


def _frequency(raw):
    return deserializeItemDict(raw) if raw else None


def _center(pos):
    return (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)


def _entityAt(pos, dimensionId):
    entity = ServerWorld().getEntityByPos(tuple(int(v) for v in pos), dimensionId)
    if entity is None or entity.getComponent(Rules.COMPONENT) is None:
        return None
    return entity


def _join(entity):
    comp = entity.getComponent(Rules.COMPONENT) if entity is not None and entity.active else None
    if comp is None or entity.blockPos is None:
        return
    pos, dimensionId = _key(entity.blockPos, entity.dimensionId)
    states = getBlockStates(pos, dimensionId) or {}
    face, facing = states.get(Rules.FACE_STATE), states.get(Rules.FACING_STATE)
    if face not in Rules.FACES or facing not in Rules.HORIZONTAL:
        return
    comp.face, comp.facing, comp.locked = face, facing, bool(states.get(Rules.LOCKED_STATE))
    strength = _strengthOf(entity, states)
    first, last = _frequency(comp.freqFirst), _frequency(comp.freqLast)
    handle = _handles.get((pos, dimensionId))
    if handle is not None and handle.alive:
        handle.setFrequency(first, last)
        handle.setStrength(strength)
        return
    _handles[(pos, dimensionId)] = _ext[0].redstone.addTransmitter(first, last, pos, dimensionId, strength=strength)


def _strengthOf(entity, states):
    analog = entity.getComponent(ANALOG_COMPONENT)
    if analog is not None:
        return int(analog.state)
    return 15 if states.get(Rules.POWERED_STATE) else 0


def _leave(pos, dimensionId):
    handle = _handles.pop(_key(pos, dimensionId), None)
    if handle is not None:
        handle.remove()


def _transmit(pos, dimensionId, strength):
    handle = _handles.get(_key(pos, dimensionId))
    if handle is not None and handle.alive:
        handle.setStrength(strength)


def readFrequency(entity, first):
    comp = entity.getComponent(Rules.COMPONENT)
    return _frequency(comp.freqFirst if first else comp.freqLast)


def setFrequency(entity, first, item):
    comp = entity.getComponent(Rules.COMPONENT)
    value = serializeItemDict(item) if item else ""
    if first:
        comp.freqFirst = value
    else:
        comp.freqLast = value
    handle = _handles.get(_key(entity.blockPos, entity.dimensionId))
    if handle is not None and handle.alive:
        handle.setFrequency(_frequency(comp.freqFirst), _frequency(comp.freqLast))


def _sound(block, on):
    kind = Rules.BUTTON_OF.get(block)
    if kind is None:
        return Rules.LEVER_SOUND
    return kind.soundOn if on else kind.soundOff


def _setPowered(entity, powered):
    pos, dimensionId = _key(entity.blockPos, entity.dimensionId)
    writeStates(pos, dimensionId, {Rules.POWERED_STATE: bool(powered)})
    playWorldSound(_sound(entity.blockName, powered), _center(pos), dimensionId, 1.0,
                   Rules.PITCH_ON if powered else Rules.PITCH_OFF)
    _transmit(pos, dimensionId, 15 if powered else 0)


def _use(entity):
    pos, dimensionId = _key(entity.blockPos, entity.dimensionId)
    powered = bool((getBlockStates(pos, dimensionId) or {}).get(Rules.POWERED_STATE))
    kind = Rules.BUTTON_OF.get(entity.blockName)
    if kind is None:
        _setPowered(entity, not powered)
        return
    if powered:
        return
    entity.getComponent(Rules.COMPONENT).pressTicks = kind.pressTicks
    _setPowered(entity, True)


def _setLocked(entity, locked):
    pos, dimensionId = _key(entity.blockPos, entity.dimensionId)
    writeStates(pos, dimensionId, {Rules.LOCKED_STATE: bool(locked)})
    entity.getComponent(Rules.COMPONENT).locked = bool(locked)
    sound, particle = WAX_ON if locked else WAX_OFF
    playWorldSound(sound, _center(pos), dimensionId)
    particleAt(dimensionId, _center(pos), particle)


def _wax(ctx, entity, locked):
    name = ctx.handItemName
    aux = int((ctx.handItem or {}).get("newAuxValue", 0) or 0)
    if name == HONEYCOMB and not locked:
        _setLocked(entity, True)
        _spend(ctx, "wax_on")
        return True
    if locked and isAxe(name, aux):
        _setLocked(entity, False)
        _spend(ctx, "wax_off")
        return True
    return False


def _clicked(ctx):
    entity = _entityAt(ctx.blockPos, ctx.dimensionId)
    if entity is None:
        return None
    states = getBlockStates(tuple(int(v) for v in ctx.blockPos), ctx.dimensionId) or {}
    face, facing = states.get(Rules.FACE_STATE), states.get(Rules.FACING_STATE)
    if face not in Rules.FACES or facing not in Rules.HORIZONTAL:
        return None
    return entity, face, facing, bool(states.get(Rules.LOCKED_STATE)), (ctx.clickX, ctx.clickY, ctx.clickZ)


def _frequencyOrWax(ctx, clicked):
    entity, face, facing, locked, hit = clicked
    if not ctx.sneaking and not locked and ctx.handItemName not in (WRENCH, LINKED_CONTROLLER):
        first = Rules.hitSlot(face, facing, hit)
        if first is not None:
            setFrequency(entity, first, _frequencyItem(ctx.handItem))
            playWorldSound(ADD_ITEM_SOUND, _center(ctx.blockPos), ctx.dimensionId, 0.25, 0.1)
            return True
    return _wax(ctx, entity, locked)


def _onUse(ctx):
    if ctx.sneaking and not ctx.isEmpty:
        return None
    clicked = _clicked(ctx)
    if clicked is None:
        return None
    if ctx.handItemName == LINKED_CONTROLLER:
        return True
    if _frequencyOrWax(ctx, clicked):
        return True
    entity, face, facing, locked, hit = clicked
    if Rules.hitsBase(face, facing, hit):
        if not ctx.sneaking:
            _use(entity)
        return True
    return True if locked else None


def _onAnalogUse(ctx):
    clicked = _clicked(ctx)
    if clicked is None:
        return None
    if ctx.handItemName == LINKED_CONTROLLER:
        return True
    if _frequencyOrWax(ctx, clicked):
        return True
    _entity, face, facing, locked, hit = clicked
    if Rules.hitsBase(face, facing, hit):
        return _analogLeverUse(ctx)
    if ctx.sneaking and not ctx.isEmpty:
        return None
    return True if locked else None


def _playerFacing(playerId):
    rot = compFactory.CreateRot(playerId).GetRot() if playerId else None
    if not rot:
        return "north"
    yaw = rot[1] % 360.0
    return ("south", "west", "north", "east")[int((yaw + 45.0) // 90.0) % 4]


def _canBuild(playerId):
    gameType = compFactory.CreateGame(levelId).GetPlayerGameType(playerId)
    return gameType not in (_GAME_TYPE.Adventure, getattr(_GAME_TYPE, "Spectator", -1))


def _takeOne(playerId):
    itemComp = compFactory.CreateItem(playerId)
    slot = itemComp.GetSelectSlotId()
    held = itemComp.GetPlayerItem(_ITEM_POS.INVENTORY, slot)
    if not held or held.get("newItemName") != Rules.ITEM:
        return False
    itemComp.SetInvItemNum(slot, max(int(held.get("count", 1)) - 1, 0))
    return True


def _convert(playerId, pos, dimensionId, vanilla):
    linked = Rules.linkedFor(vanilla)
    states = compFactory.CreateBlockState(levelId).GetBlockStates(pos, dimensionId) or {}
    if vanilla == Rules.VANILLA_LEVER:
        face, facing, powered = Rules.fromVanillaLever(states, _playerFacing(playerId))
    else:
        face, facing, _powered = Rules.fromVanillaButton(states, _playerFacing(playerId))
        powered = False
    return _placeLinked(playerId, pos, dimensionId, linked, {Rules.FACE_STATE: face, Rules.FACING_STATE: facing,
                                                             Rules.POWERED_STATE: powered, Rules.LOCKED_STATE: False})


def _placeLinked(playerId, pos, dimensionId, linked, states):
    aux = getAuxFromBlockStates(linked, states)
    if aux is None:
        return False
    if compFactory.CreateGame(levelId).GetPlayerGameType(playerId) != _GAME_TYPE.Creative and not _takeOne(playerId):
        return False
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": linked, "aux": aux}, 0, dimensionId)
    playControllerPutSound(pos, dimensionId)
    return True


def _onMainAnalogLever(ctx):
    if ctx.handItemName != Rules.ITEM or ctx.playerId not in (serverApi.GetPlayerList() or ()):
        return None
    if not _canBuild(ctx.playerId):
        return None
    pos = tuple(int(v) for v in ctx.blockPos)
    states = getBlockStates(pos, ctx.dimensionId) or {}
    face, facing = states.get(Rules.FACE_STATE), states.get(Rules.FACING_STATE)
    if face not in Rules.FACES or facing not in Rules.HORIZONTAL:
        return None
    _placeLinked(ctx.playerId, pos, ctx.dimensionId, Rules.ANALOG_LEVER,
                 {Rules.FACE_STATE: face, Rules.FACING_STATE: facing, Rules.POWER_STATE: 0, Rules.LOCKED_STATE: False})
    return True


def _conversionTarget(args, playerId):
    if not playerId or not _canBuild(playerId):
        return None
    item = args.get("itemDict") or {}
    vanilla = args.get("blockName") or args.get("fullName")
    if item.get("newItemName") != Rules.ITEM or vanilla not in Rules.VANILLA_BASES:
        return None
    return (int(args.get("x", 0)), int(args.get("y", 0)), int(args.get("z", 0))), vanilla


def _onBlockUse(args):
    if args.get("cancel"):
        return
    playerId = args.get("playerId")
    target = _conversionTarget(args, playerId)
    if target is None:
        return
    args["cancel"] = True
    _convert(playerId, target[0], args.get("dimensionId", 0), target[1])


def _onItemUseOn(args):
    if args.get("ret"):
        return
    playerId = args.get("entityId")
    target = _conversionTarget(args, playerId)
    if target is None:
        return
    args["ret"] = True
    _convert(playerId, target[0], args.get("dimensionId", 0), target[1])


def wrenchRevert(entity, playerId, pickUp):
    if entity is None or entity.blockPos is None:
        return
    pos, dimensionId = _key(entity.blockPos, entity.dimensionId)
    blockInfo = compFactory.CreateBlockInfo(levelId)
    block = blockInfo.GetBlockNew(pos, dimensionId) or {}
    vanilla = Rules.baseOf(block.get("name"))
    if vanilla is None:
        return
    states = getBlockStates(pos, dimensionId) or {}
    face, facing = states.get(Rules.FACE_STATE, "floor"), states.get(Rules.FACING_STATE, "north")
    creative = _isCreativeMode(playerId)
    if not creative:
        giveItemToPlayer(playerId, {"newItemName": Rules.ITEM, "count": 1}, dimensionId)
    playControllerTakeSound(pos, dimensionId)
    if pickUp:
        if not creative:
            giveItemToPlayer(playerId, {"newItemName": vanilla, "count": 1}, dimensionId)
        blockDestroyParticle(dimensionId, pos, block.get("name"), block.get("aux", 0))
        blockInfo.SetBlockNew(pos, {"name": "minecraft:air"}, 0, dimensionId)
        playBlockBreakSound(pos, block.get("name"), dimensionId=dimensionId)
        _playWrenchRemoveSound(pos, dimensionId=dimensionId)
        return
    if vanilla == Rules.MAIN_ANALOG_LEVER:
        vanillaStates = {Rules.FACE_STATE: face, Rules.FACING_STATE: facing, Rules.POWER_STATE: 0}
    elif vanilla == Rules.VANILLA_LEVER:
        vanillaStates = Rules.toVanillaLever(face, facing, bool(states.get(Rules.POWERED_STATE)))
    else:
        vanillaStates = Rules.toVanillaButton(face, facing, False)
    aux = getAuxFromBlockStates(vanilla, vanillaStates)
    blockInfo.SetBlockNew(pos, {"name": vanilla, "aux": aux if aux is not None else 0}, 0, dimensionId)


def _settleAnalog(entity, analog):
    if analog.lastChange > 0:
        return
    handle = _handles.get(_key(entity.blockPos, entity.dimensionId))
    if handle is not None and handle.alive and handle.strength != int(analog.state):
        handle.setStrength(int(analog.state))


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedLinkedTransmitterSystem(System):
        requiredComponents = [Rules.COMPONENT]

        def __init__(self, world):
            super(CreateConnectedLinkedTransmitterSystem, self).__init__(world)
            self._pending = set()

        def onEntityAdded(self, entity):
            super(CreateConnectedLinkedTransmitterSystem, self).onEntityAdded(entity)
            self._pending.add(entity.id)

        def onEntityRemoved(self, entity):
            self._pending.discard(entity.id)
            if entity.blockPos is not None:
                _leave(entity.blockPos, entity.dimensionId)
            super(CreateConnectedLinkedTransmitterSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            self._pending.discard(entity.id)
            parked = getattr(self._world, "isParkedBlock", None)
            if entity.blockPos is not None and not (parked is not None and parked(entity.blockPos, entity.dimensionId)):
                _leave(entity.blockPos, entity.dimensionId)
            super(CreateConnectedLinkedTransmitterSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            if self._pending:
                pending, self._pending = self._pending, set()
                for entityId in pending:
                    _join(self._world.getEntity(entityId))
            for entity in list(self._matchedEntities):
                comp = entity.getComponent(Rules.COMPONENT)
                if comp is None or not entity.active or entity.blockPos is None:
                    continue
                analog = entity.getComponent(ANALOG_COMPONENT)
                if analog is not None:
                    _settleAnalog(entity, analog)
                elif comp.pressTicks > 0:
                    comp.pressTicks -= 1
                    if comp.pressTicks == 0:
                        _setPowered(entity, False)


def _onChunkDiscarded(args):
    dimensionId = args.get("dimension")
    for blockEntity in args.get("blockEntities") or ():
        pos = (blockEntity.get("posX"), blockEntity.get("posY"), blockEntity.get("posZ"))
        if (pos, dimensionId) in _handles:
            _leave(pos, dimensionId)


def _onNeighborChanged(args):
    if args.get("blockName") in Rules.BLOCKS:
        breakIfUnsupported(args)


def transformStates(states, transform):
    out = dict(states)
    face, facing = states.get(Rules.FACE_STATE), states.get(Rules.FACING_STATE)
    if face not in Rules.FACES or facing not in Rules.HORIZONTAL:
        return out
    if transform.axis == "y":
        out[Rules.FACING_STATE] = transform.apply(facing)
    else:
        out[Rules.FACE_STATE], out[Rules.FACING_STATE] = faceAttachedTurn(face, facing, transform.axis, transform.turns)
    return out


def _registerSchematic(ctx):
    ext = ctx.ext
    for block in Rules.BLOCKS:
        registerFaceAttachedBlock(block, Rules.FACING_STATE)
    if ctx.hasCapability("block_state_transforms"):
        for block in Rules.BLOCKS:
            result = ext.schematic.registerStateTransform(block, transformStates)
            if not (result or {}).get("ok"):
                diagnostic("linked transmitter state transform not registered: %s %s" % (block, (result or {}).get("error")))
    if ctx.hasCapability("schematic_block_rules"):
        ext.schematic.registerSafeFields(Rules.COMPONENT, ("freqFirst", "freqLast"))
    if ctx.hasCapability("schematic_block_item_lists"):
        ext.schematic.registerBlockItems({block: [Rules.baseOf(block), Rules.ITEM] for block in Rules.BLOCKS})
    if ctx.hasCapability("brittle_blocks"):
        for block in Rules.BLOCKS:
            result = ext.registerBrittleBlock(block)
            if not (result or {}).get("ok"):
                diagnostic("linked transmitter not brittle: %s %s" % (block, (result or {}).get("error")))


def registerLinkedTransmitters(ctx):
    del _ext[:]
    _ext.append(ctx.ext)
    registerBlocks(ctx.ext)
    _registerSystem()
    for block in Rules.BLOCKS:
        onBlock(block, cancelUI=True)(_onAnalogUse if block == Rules.ANALOG_LEVER else _onUse)
        frequencyHolders.register(block, readFrequency, setFrequency)
    onBlock(Rules.MAIN_ANALOG_LEVER, priority=CONVERT_PRIORITY)(_onMainAnalogLever)
    whiteList = compFactory.CreateBlockUseEventWhiteList(levelId)
    for vanilla in Rules.VANILLA_BASES:
        whiteList.AddBlockItemListenForUseEvent(vanilla + ":*")
    listenServerEvent("ServerBlockUseEvent", _onBlockUse)
    listenServerEvent("ServerItemUseOnEvent", _onItemUseOn)
    listenServerEvent("ChunkAcquireDiscardedServerEvent", _onChunkDiscarded)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    _registerSchematic(ctx)
