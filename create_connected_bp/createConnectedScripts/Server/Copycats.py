# -*- coding: utf-8 -*-

import random

from ..CreateSDK.AddonHooks import server as addonHooks
from ..CreateSDK.BuildPermission import mayBuild
from ..CreateSDK.Copycats import addShape
from ..CreateSDK.FluidTankUse import checkCooldown
from ..CreateSDK.KineticPlacement import _getNearestLookingDirection
from ..CreateSDK.LinkedTransmitterServer import _isCreativeMode, _playWrenchRemoveSound, giveItemToPlayer, playWorldSound
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerCopycats import (acceptUse, captureEcsPersistentSnapshot, chunkLoaded, getCopycatManager,
                                        isConnectionException, isFaceSturdy, isFenceGate, isPaneOrBars, isRestoringContraptionBlock,
                                        isWall, refreshStairAt, refreshWallAt, restoreEcsPersistentSnapshot, setShapeSneakWrench,
                                        statesChanged)
from ..CreateSDK.ServerInteractions import _broadcastFakeTryPlaceBlock, onBlock, onMatch
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..CreateSDK.ServerRedstone import horizontalPlacementFacing
from ..CreateSDK.Unobstructed import isClear, isUnobstructed
from ..CreateSDK.WorldEffects import playBlockPlaceSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Copycats
from .EventListen import listenServerEvent
from .SignalWatch import powerWhenPlaced, watchState

compFactory = serverApi.GetEngineCompFactory()

REFRESH_DELAY = 0.05
RESHOW_DELAY = 0.1
STACK_PRIORITY = -10
CLAIM_PRIORITY = 10
GATE_USE = "copycat_fence_gate"
_AIR = "minecraft:air"
_PLACEHOLDER = {"name": "minecraft:stone", "aux": 0}

_pending = set()
_placed = set()
_flushScheduled = [False]


def _nameAt(pos, dimensionId):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(tuple(pos), dimensionId) or {}).get("name") or _AIR


def _states(pos, dimensionId):
    return compFactory.CreateBlockState(levelId).GetBlockStates(tuple(pos), dimensionId) or {}


def _setStates(pos, dimensionId, states):
    if not compFactory.CreateBlockState(levelId).SetBlockStates(tuple(pos), states, dimensionId):
        return False
    statesChanged(dimensionId, tuple(pos))
    return True


def mergeStates(pos, dimensionId, wanted):
    states = _states(pos, dimensionId)
    if all(states.get(key) == value for key, value in wanted.items()):
        return False
    states = dict(states)
    states.update(wanted)
    return _setStates(pos, dimensionId, states)


def _offset(pos, side):
    dx, dy, dz = Copycats.NORMALS[side]
    return (pos[0] + dx, pos[1] + dy, pos[2] + dz)


def _click(args):
    return (float(args.get("clickX", 0.5) or 0.0), float(args.get("clickY", 0.5) or 0.0),
            float(args.get("clickZ", 0.5) or 0.0))


def _shapeAt(pos, dimensionId):
    return Copycats.shapeOf(_nameAt(pos, dimensionId))


def isWrench(itemName):
    return itemName == "create:wrench" or bool(addonHooks.active and addonHooks.isWrench(itemName))


def _itemCounter(shape):
    return lambda states: Copycats.itemCount(shape, states)


def _boardSneakWrench(playerId, blockPos, dimensionId, blockName, args):
    face = Copycats.faceName(args.get("face"))
    if face is None:
        return False
    states = _states(blockPos, dimensionId)
    removed = Copycats.boardRemovedFace(states, face, _click(args))
    if removed is None:
        return False
    removedState = Copycats.FACE_STATES[removed]
    states = dict(states)
    states[removedState] = False
    if not _setStates(blockPos, dimensionId, states) or _states(blockPos, dimensionId).get(removedState, True):
        return True
    if not _isCreativeMode(playerId):
        giveItemToPlayer(playerId, {"newItemName": Copycats.BOARD, "count": 1}, dimensionId)
    _playWrenchRemoveSound(blockPos, dimensionId=dimensionId)
    return True


def _placementAux(blockName, states):
    aux = getAuxFromBlockStates(blockName, states)
    return None if aux is None else int(aux)


def _heading(playerId):
    return Copycats.OPPOSITE.get(horizontalPlacementFacing({"entityId": playerId}), "north")


def _lookAxis(args):
    return Copycats.AXIS_OF[Copycats.FACES[int(_getNearestLookingDirection(args))]]


def _placeStates(shape, args):
    face = Copycats.faceName(args.get("face"))
    if face is None:
        return None
    hit = Copycats.localHit(face, _click(args))
    if shape == Copycats.SLAB:
        return Copycats.slabPlacement(face, hit, _lookAxis(args))
    if shape == Copycats.BEAM:
        return {Copycats.AXIS_STATE: _lookAxis(args)}
    if shape == Copycats.VERTICAL_STEP:
        return {Copycats.FACING_STATE: Copycats.verticalStepFacing(face, hit)}
    if shape == Copycats.BOARD:
        states = dict.fromkeys(Copycats.FACE_STATES.values(), False)
        states[Copycats.FACE_STATES[Copycats.OPPOSITE[face]]] = True
        return states
    if shape == Copycats.FENCE:
        pos = (args["x"], args["y"], args["z"])
        return _fenceStates(pos, args.get("dimensionId", 0), {})
    if shape in Copycats.TRAITS:
        return Copycats.facedPlacement(shape, face, hit, _heading(args["entityId"]))
    return None


def _onPlace(shape, args):
    states = _placeStates(shape, args)
    if not states:
        return
    current = dict(Copycats.permutations(shape)[0])
    current.update(states)
    aux = _placementAux(shape, current)
    if aux is not None:
        args["auxData"] = aux


def _placementClass(shape):
    class CreateConnectedCopycatPlacement(PlacementRules):
        BLOCK_ID = shape

        def onPlace(self, args):
            _onPlace(shape, args)

    return CreateConnectedCopycatPlacement


def _onPlaced(args):
    if args.get("fullName") != Copycats.FENCE_GATE:
        return
    _refreshGate((args["x"], args["y"], args["z"]), args.get("dimensionId", 0), placed=True)


def _onBlockEntityPlaced(args):
    if args.get("blockName") in Copycats.CONNECTION_STATES and not isRestoringContraptionBlock():
        _schedule((args["posX"], args["posY"], args["posZ"]), args.get("dimension", 0), _placed)


def _neighbor(pos, dimensionId, side):
    neighbor = _offset(pos, side)
    name = _nameAt(neighbor, dimensionId)
    if name == _AIR and (neighbor[0] >> 4, neighbor[2] >> 4) != (pos[0] >> 4, pos[2] >> 4) and not chunkLoaded(neighbor, dimensionId):
        return neighbor, None
    return neighbor, name


def _isFence(blockName):
    return blockName == Copycats.FENCE or (blockName.startswith("minecraft:") and blockName.endswith("_fence"))


def _fenceConnects(pos, dimensionId, side, current):
    neighbor, name = _neighbor(pos, dimensionId, side)
    if name is None:
        return current
    if name == _AIR:
        return False
    if _isFence(name):
        return True
    if isFenceGate(name):
        return Copycats.gateInLine(_states(neighbor, dimensionId), side)
    if isConnectionException(name) or isWall(name) or isPaneOrBars(name):
        return False
    return bool(isFaceSturdy(neighbor, dimensionId, Copycats.OPPOSITE[side], name))


def _fenceStates(pos, dimensionId, states):
    return {state: _fenceConnects(pos, dimensionId, side, bool(states.get(state)))
            for side, state in Copycats.SIDE_STATES.items()}


def _refreshFence(pos, dimensionId):
    mergeStates(pos, dimensionId, _fenceStates(pos, dimensionId, _states(pos, dimensionId)))


def _playGateSound(pos, dimensionId, opened):
    center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
    playWorldSound("open.fence_gate" if opened else "close.fence_gate", center, dimensionId, 1.0, random.random() * 0.1 + 0.9)


def _besideWall(pos, dimensionId, facing, current):
    names = [_neighbor(pos, dimensionId, side)[1] for side in Copycats.gateSides(facing)]
    if any(name is not None and isWall(name) for name in names):
        return True
    return current if None in names else False


def _refreshGate(pos, dimensionId, placed=False):
    states = _states(pos, dimensionId)
    facing = states.get(Copycats.CARDINAL_STATE)
    if facing not in Copycats.CLOCKWISE:
        return
    wanted = {Copycats.IN_WALL_STATE: _besideWall(pos, dimensionId, facing, bool(states.get(Copycats.IN_WALL_STATE)))}
    if placed:
        powered = powerWhenPlaced(tuple(pos), dimensionId)
        if powered != bool(states.get(Copycats.POWERED_STATE)):
            wanted.update({Copycats.POWERED_STATE: powered, Copycats.OPEN_STATE: powered})
    mergeStates(pos, dimensionId, wanted)


def _setGatePowered(pos, dimensionId, powered):
    opened = bool(_states(pos, dimensionId).get(Copycats.OPEN_STATE))
    mergeStates(pos, dimensionId, {Copycats.POWERED_STATE: powered, Copycats.OPEN_STATE: powered})
    if opened != powered:
        _playGateSound(pos, dimensionId, powered)


def refreshConnections(pos, dimensionId, placed=False):
    shape = _shapeAt(pos, dimensionId)
    if shape == Copycats.FENCE:
        _refreshFence(pos, dimensionId)
    elif shape == Copycats.FENCE_GATE:
        _refreshGate(pos, dimensionId, placed)
    elif shape == Copycats.STAIRS:
        refreshStairAt(pos, dimensionId)
    elif shape == Copycats.WALL:
        refreshWallAt(pos, dimensionId)


def _flush():
    _flushScheduled[0] = False
    pending, placed = list(_pending), list(_placed)
    _pending.clear()
    _placed.clear()
    for dimensionId, pos in pending:
        refreshConnections(pos, dimensionId)
    for dimensionId, pos in placed:
        if Copycats.isUnconnected(_shapeAt(pos, dimensionId), _states(pos, dimensionId)):
            refreshConnections(pos, dimensionId)


def _schedule(pos, dimensionId, waiting):
    waiting.add((dimensionId, tuple(pos)))
    if not _flushScheduled[0]:
        _flushScheduled[0] = True
        compFactory.CreateGame(levelId).AddTimer(REFRESH_DELAY, _flush)


def _onNeighborChanged(args):
    if args.get("blockName") not in (Copycats.FENCE, Copycats.FENCE_GATE):
        return
    if args.get("neighborPosY") != args.get("posY"):
        return
    _schedule((args["posX"], args["posY"], args["posZ"]), args.get("dimensionId", 0), _pending)


def toggleGate(pos, dimensionId, userFacing):
    toggled = Copycats.gateToggled(_states(pos, dimensionId), userFacing)
    _setStates(pos, dimensionId, toggled)
    _playGateSound(pos, dimensionId, bool(toggled.get(Copycats.OPEN_STATE)))


def _claimGate(ctx):
    if acceptUse:
        return not acceptUse(ctx, GATE_USE)
    return not checkCooldown(ctx.playerId, ctx.blockPos)


def _useGate(ctx):
    if isWrench(ctx.handItemName):
        return False
    if ctx.sneaking and not ctx.isEmpty:
        return False
    toggleGate(ctx.blockPos, ctx.dimensionId, _heading(ctx.playerId))
    return True


def _isCopycatItemUse(ctx):
    return Copycats.shapeOf(ctx.handItemName) is not None


def _reshow(pos, dimensionId):
    data = getCopycatManager().captureForContraption(pos, dimensionId)
    if data:
        getCopycatManager().restoreFromContraption(pos, dimensionId, data)


def _becomeDouble(pos, dimensionId, states):
    aux = getAuxFromBlockStates(Copycats.SLAB, states)
    if aux is None:
        return False
    blockInfo = compFactory.CreateBlockInfo(levelId)
    before, kept = blockInfo.GetBlockNew(pos, dimensionId), captureEcsPersistentSnapshot(pos, dimensionId, Copycats.SLAB)
    blockInfo.SetBlockNew(pos, _PLACEHOLDER, 0, dimensionId, False, False)
    doubled = bool(blockInfo.SetBlockNew(pos, {"name": Copycats.SLAB, "aux": aux}, 0, dimensionId))
    if not doubled:
        blockInfo.SetBlockNew(pos, {"name": before["name"], "aux": before["aux"]}, 0, dimensionId)
    restoreEcsPersistentSnapshot(pos, dimensionId, kept)
    compFactory.CreateGame(levelId).AddTimer(RESHOW_DELAY, _reshow, pos, dimensionId)
    return doubled


def _spendOne(ctx, pos):
    playBlockPlaceSound(pos, ctx.handItemName, dimensionId=ctx.dimensionId)
    if not _isCreativeMode(ctx.playerId):
        count = int((ctx.handItem or {}).get("count", 1) or 1)
        compFactory.CreateItem(ctx.playerId).SetInvItemNum(ctx.selectSlot, max(count - 1, 0))


def _placeBeside(ctx, pos):
    blockInfo = compFactory.CreateBlockInfo(levelId)
    if not blockInfo.MayPlace(ctx.handItemName, pos, ctx.clickedFace, ctx.dimensionId):
        return True
    args = dict(zip(("x", "y", "z"), pos), fullName=ctx.handItemName, auxData=0, dimensionId=ctx.dimensionId, entityId=ctx.playerId,
                face=ctx.clickedFace, clickX=ctx.clickX, clickY=ctx.clickY, clickZ=ctx.clickZ, cancel=False)
    if ctx.handItemName in Copycats.TRAITS:
        _onPlace(ctx.handItemName, args)
    _broadcastFakeTryPlaceBlock(args)
    where = (args["x"], args["y"], args["z"])
    if args["cancel"] or isUnobstructed and not isUnobstructed(args["fullName"], args["auxData"], where, ctx.dimensionId):
        return True
    if blockInfo.SetBlockNew(where, {"name": args["fullName"], "aux": args["auxData"]}, 0, ctx.dimensionId):
        _onPlaced(args)
        _spendOne(ctx, where)
    return True


def _useCopycatItem(ctx):
    face = Copycats.faceName(ctx.clickedFace)
    if face is None or not mayBuild(serverApi, ctx.playerId):
        return False
    click = (ctx.clickX, ctx.clickY, ctx.clickZ)
    target = _offset(ctx.blockPos, face)
    found = Copycats.stackTarget(ctx.blockName, _states(ctx.blockPos, ctx.dimensionId), _nameAt(target, ctx.dimensionId),
                        _states(target, ctx.dimensionId), ctx.handItemName, face, click, ctx.sneaking)
    if found is None:
        return ctx.blockName in Copycats.OUTLINES and _placeBeside(ctx, target)
    adjacent, states = found
    pos = target if adjacent else ctx.blockPos
    write = _becomeDouble if ctx.handItemName == Copycats.SLAB else _setStates
    extra = Copycats.stackedBoxes(_states(pos, ctx.dimensionId), states)
    if (not isClear or isClear(extra, pos, ctx.dimensionId)) and write(pos, ctx.dimensionId, states):
        _spendOne(ctx, pos)
    return True


def _transform(shape):
    return lambda states, transform: Copycats.transformStates(shape, states, transform)


def _registerTransforms(ctx):
    if not ctx.hasCapability("block_state_transforms"):
        return
    for shape in Copycats.SHAPES:
        if not Copycats.SHAPES[shape]:
            continue
        result = ctx.ext.schematic.registerStateTransform(shape, _transform(shape))
        if not (result or {}).get("ok"):
            diagnostic("copycat state transform not registered: %s %s" % (shape, (result or {}).get("error")))
            return


def registerShapes():
    for shape in Copycats.SHAPES:
        addShape(shape, itemCount=_itemCounter(shape), states=Copycats.appearanceStates(shape))


def _registerMovement(ctx):
    if ctx.hasCapability("movable_empty_collider"):
        ctx.ext.registerMovableEmptyCollider(Copycats.FENCE_GATE)
    if ctx.hasCapability("moved_block_refresh"):
        for shape in (Copycats.FENCE, Copycats.FENCE_GATE):
            ctx.ext.registerMovedBlockRefresh(shape, refreshConnections)
    Copycats.registerOpenableGate(ctx)


def registerCopycats(ctx):
    registerShapes()
    setShapeSneakWrench(Copycats.BOARD, _boardSneakWrench)
    for shape in (Copycats.SLAB, Copycats.BEAM, Copycats.VERTICAL_STEP, Copycats.BOARD, Copycats.FENCE):
        _placementClass(shape)
    onBlock(Copycats.FENCE_GATE, priority=CLAIM_PRIORITY)(_claimGate)
    onBlock(Copycats.FENCE_GATE)(_useGate)
    onMatch(_isCopycatItemUse, priority=STACK_PRIORITY)(_useCopycatItem)
    listenServerEvent("EntityPlaceBlockAfterServerEvent", _onPlaced)
    listenServerEvent("ServerPlaceBlockEntityEvent", _onBlockEntityPlaced)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    watchState(Copycats.FENCE_GATE, Copycats.POWERED_STATE, _setGatePowered, placed=False)
    Copycats.registerPickBoxes(ctx, "server")
    _registerTransforms(ctx)
    _registerMovement(ctx)
