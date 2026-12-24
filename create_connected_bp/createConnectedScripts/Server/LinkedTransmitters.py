# -*- coding: utf-8 -*-

from ..CreateSDK.AnalogLeverServer import _analogLeverUse
from ..CreateSDK.ItemData import deserializeItemDict, serializeItemDict
from ..CreateSDK.LinkedTransmitterServer import (_frequencyItem, _isCreativeMode, _playWrenchRemoveSound, _spend, acceptUse,
                                                 breakIfUnsupported, checkCooldown, giveItemToPlayer, isAxe,
                                                 isCrosshairAim, playControllerPutSound, playControllerTakeSound,
                                                 playWorldSound)
from ..CreateSDK.ContraptionAttach import registerFaceAttachedBlock
from ..CreateSDK.ContraptionStorage import registerSnapshotRestore
from ..CreateSDK.DualSlots import hit as dualHit
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Faces import faceAttachedTurn
from ..CreateSDK.FrequencyHolders import server as frequencyHolders
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerConsumedUse import register as registerConsumedUse
from ..CreateSDK.ServerInteractions import CONSUMED_NO_SWING, onBlock, onMatch, swingPlayerHand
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
WRENCH_PRIORITY = 55
PRESS_NAME = "lever"
REPEAT_COOLDOWN = 0.2
ADD_ITEM_SOUND = "block.itemframe.add_item"
WAX_ON = ("copper.wax.on", "create:copper_wax_on")
WAX_OFF = ("copper.wax.off", "create:copper_wax_off")
_GAME_TYPE = serverApi.GetMinecraftEnum().GameType
_ITEM_POS = serverApi.GetMinecraftEnum().ItemPosType

_REFUSED = CONSUMED_NO_SWING or True

_LOOKING = {2: "south", 3: "north", 4: "east", 5: "west"}

_handles = {}
_ext = []
_reverted = {}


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


def _onRestored(entity, _comp, _snapshot):
    if entity.blockPos is not None and _key(entity.blockPos, entity.dimensionId) in _handles:
        _join(entity)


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


class _Click(object):
    deployer = False

    def __init__(self, playerId, blockPos, dimensionId):
        self.playerId, self.blockPos, self.dimensionId = playerId, blockPos, dimensionId


def _claim(ctx):
    if acceptUse:
        return acceptUse(ctx, PRESS_NAME)
    return checkCooldown(ctx.playerId, tuple(int(v) for v in ctx.blockPos), REPEAT_COOLDOWN)


def _waxes(ctx, locked):
    if not locked:
        return True if ctx.handItemName == Rules.HONEYCOMB else None
    return False if isAxe(ctx.handItemName, int((ctx.handItem or {}).get("newAuxValue", 0) or 0)) else None


def _clicked(ctx):
    entity = _entityAt(ctx.blockPos, ctx.dimensionId)
    if entity is None:
        return None
    states = getBlockStates(tuple(int(v) for v in ctx.blockPos), ctx.dimensionId) or {}
    face, facing = states.get(Rules.FACE_STATE), states.get(Rules.FACING_STATE)
    if face not in Rules.FACES or facing not in Rules.HORIZONTAL:
        return None
    return entity, face, facing, bool(states.get(Rules.LOCKED_STATE))


def _writeFrequency(ctx, entity, first):
    setFrequency(entity, first, _frequencyItem(ctx.handItem))
    playWorldSound(ADD_ITEM_SOUND, _center(ctx.blockPos), ctx.dimensionId, 0.25, 0.1)


def _useBase(ctx, entity):
    if entity.blockName == Rules.ANALOG_LEVER:
        return _analogLeverUse(ctx)
    if not ctx.sneaking and _claim(ctx):
        _use(entity)
    return True


def _target(ctx, entity, face, facing):
    return Rules.clickTarget(entity.blockName, face, facing, (ctx.clickX, ctx.clickY, ctx.clickZ), dualHit or None,
                             not isCrosshairAim(ctx.playerId))


def _holdsWrench(ctx):
    return ctx.handItemName == Rules.WRENCH and not ctx.sneaking and ctx.blockName in Rules.BLOCKS


def _onWrench(ctx):
    clicked = _clicked(ctx)
    if clicked is None:
        return None
    entity, face, facing, locked = clicked
    if _target(ctx, entity, face, facing) == Rules.BASE:
        return _useBase(ctx, entity)
    if locked or not _claim(ctx):
        return True
    _reverted[ctx.playerId] = _key(ctx.blockPos, ctx.dimensionId)
    return None


def _onUse(ctx):
    clicked = _clicked(ctx)
    if clicked is None:
        return None
    entity, face, facing, locked = clicked
    if ctx.deployer:
        return _deployerUse(ctx, entity, face, facing)
    if ctx.handItemName == Rules.LINKED_CONTROLLER:
        return True
    target = _target(ctx, entity, face, facing)
    if target in Rules.SLOTS and not ctx.sneaking and not locked and ctx.handItemName != Rules.WRENCH:
        if _claim(ctx):
            _writeFrequency(ctx, entity, target == Rules.FIRST)
        return True
    waxes = _waxes(ctx, locked)
    if waxes is not None:
        if _claim(ctx):
            _setLocked(entity, waxes)
            _spend(ctx, "wax_on" if waxes else "wax_off")
        return True
    if target == Rules.BASE:
        return _useBase(ctx, entity)
    return True if locked else None


def _deployerUse(ctx, entity, face, facing):
    if ctx.isEmpty:
        return None
    if ctx.handItemName in (Rules.WRENCH, Rules.LINKED_CONTROLLER):
        return _useBase(ctx, entity)
    _writeFrequency(ctx, entity, Rules.deployerSlot(face, facing, ctx.clickedFace))
    return True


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


def _convert(pos, dimensionId, base, facing, take):
    linked, states = Rules.converted(base, getBlockStates(pos, dimensionId) or {}, facing) or (None, None)
    aux = getAuxFromBlockStates(linked, states) if linked else None
    if aux is None or not take():
        return False
    compFactory.CreateBlockInfo(levelId).SetBlockNew(pos, {"name": linked, "aux": aux}, 0, dimensionId)
    playControllerPutSound(pos, dimensionId)
    return True


def _convertByPlayer(playerId, pos, dimensionId, base):
    return _claim(_Click(playerId, pos, dimensionId)) and _convert(
        pos, dimensionId, base, _playerFacing(playerId), lambda: _isCreativeMode(playerId) or _takeOne(playerId))


def _onDeployerBase(ctx):
    if not ctx.deployer or ctx.handItemName != Rules.ITEM:
        return None

    def take():
        ctx.deployerConsume(1)
        return True

    return _convert(tuple(int(v) for v in ctx.blockPos), ctx.dimensionId, ctx.blockName, _LOOKING.get(ctx.clickedFace, "north"), take)


def _onMainAnalogLever(ctx):
    if ctx.deployer:
        return _onDeployerBase(ctx)
    if ctx.handItemName != Rules.ITEM or ctx.playerId not in (serverApi.GetPlayerList() or ()):
        return None
    pos = tuple(int(v) for v in ctx.blockPos)
    if _canBuild(ctx.playerId) and _convertByPlayer(ctx.playerId, pos, ctx.dimensionId, Rules.MAIN_ANALOG_LEVER):
        return True
    return _REFUSED


def _conversionTarget(args, playerId):
    if not playerId or not _canBuild(playerId):
        return None
    item = args.get("itemDict") or {}
    vanilla = args.get("blockName") or args.get("fullName")
    if item.get("newItemName") != Rules.ITEM or vanilla not in Rules.VANILLA_BASES:
        return None
    return (int(args.get("x", 0)), int(args.get("y", 0)), int(args.get("z", 0))), vanilla


def _stillWrenching(playerId, args):
    cell = _key((args.get("x", 0), args.get("y", 0), args.get("z", 0)), args.get("dimensionId", 0))
    if _reverted.get(playerId) != cell or (args.get("itemDict") or {}).get("newItemName") == Rules.ITEM:
        return False
    if not _claim(_Click(playerId, *cell)):
        return True
    del _reverted[playerId]
    return False


def _onBlockUse(args):
    if args.get("cancel"):
        return
    playerId = args.get("playerId")
    if _stillWrenching(playerId, args):
        args["cancel"] = True
        return
    target = _conversionTarget(args, playerId)
    if target is None:
        return
    args["cancel"] = True
    _convertByPlayer(playerId, target[0], args.get("dimensionId", 0), target[1])


def _onItemUseOn(args):
    if args.get("ret"):
        return
    playerId = args.get("entityId")
    target = _conversionTarget(args, playerId)
    if target is None:
        return
    args["ret"] = True
    if _convertByPlayer(playerId, target[0], args.get("dimensionId", 0), target[1]) and swingPlayerHand:
        swingPlayerHand(playerId)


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


def registerConsumedUseServer(_ctx):
    registerConsumedUse(Rules.BLOCKS)


def registerLinkedTransmitters(ctx):
    del _ext[:]
    _ext.append(ctx.ext)
    registerBlocks(ctx.ext)
    _registerSystem()
    for block in Rules.BLOCKS:
        onBlock(block, cancelUI=True, sneakBypass=True, deployerUsable=True)(_onUse)
        frequencyHolders.register(block, readFrequency, setFrequency)
    registerSnapshotRestore(Rules.COMPONENT, _onRestored)
    onMatch(_holdsWrench, priority=WRENCH_PRIORITY)(_onWrench)
    onBlock(Rules.MAIN_ANALOG_LEVER, priority=CONVERT_PRIORITY, deployerUsable=True)(_onMainAnalogLever)
    whiteList = compFactory.CreateBlockUseEventWhiteList(levelId)
    for vanilla in Rules.VANILLA_BASES:
        whiteList.AddBlockItemListenForUseEvent(vanilla + ":*")
        onBlock(vanilla, deployerUsable=True)(_onDeployerBase)
    listenServerEvent("ServerBlockUseEvent", _onBlockUse)
    listenServerEvent("ServerItemUseOnEvent", _onItemUseOn)
    listenServerEvent("ChunkAcquireDiscardedServerEvent", _onChunkDiscarded)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    _registerSchematic(ctx)
