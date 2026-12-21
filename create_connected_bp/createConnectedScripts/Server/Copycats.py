# -*- coding: utf-8 -*-

from ..CreateSDK.Copycats import addShape
from ..CreateSDK.FluidTankUse import checkCooldown
from ..CreateSDK.KineticPlacement import _getNearestLookingDirection
from ..CreateSDK.LinkedTransmitterServer import _isCreativeMode, _playWrenchRemoveSound, giveItemToPlayer, playWorldSound
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerCopycats import (isConnectionException, isFaceSturdy, isFenceGate, isWall, setShapeSneakWrench,
                                        statesChanged)
from ..CreateSDK.ServerInteractions import onBlock, onMatch
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..CreateSDK.ServerRedstone import horizontalPlacementFacing
from ..CreateSDK.WorldEffects import playBlockPlaceSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Copycats
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

REFRESH_DELAY = 0.05
STACK_PRIORITY = -10
_SIDES = ("north", "south", "east", "west")
_OFFSETS = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0)}
_WRENCHES = ("create:wrench",)

_pending = set()
_flushScheduled = [False]


def _nameAt(pos, dimensionId):
    return (compFactory.CreateBlockInfo(levelId).GetBlockNew(tuple(pos), dimensionId) or {}).get("name") or "minecraft:air"


def _states(pos, dimensionId):
    return compFactory.CreateBlockState(levelId).GetBlockStates(tuple(pos), dimensionId) or {}


def _setStates(pos, dimensionId, states):
    if not compFactory.CreateBlockState(levelId).SetBlockStates(tuple(pos), states, dimensionId):
        return False
    statesChanged(dimensionId, tuple(pos))
    return True


def _offset(pos, side):
    dx, dy, dz = Copycats.NORMALS[side]
    return (pos[0] + dx, pos[1] + dy, pos[2] + dz)


def _click(args):
    return (float(args.get("clickX", 0.5) or 0.0), float(args.get("clickY", 0.5) or 0.0),
            float(args.get("clickZ", 0.5) or 0.0))


def _shapeAt(pos, dimensionId):
    return Copycats.shapeOf(_nameAt(pos, dimensionId))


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
        return _fenceStates(pos, args.get("dimensionId", 0))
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
    _refreshGate((args["x"], args["y"], args["z"]), args.get("dimensionId", 0), power=True)


def _isFence(blockName):
    return blockName == Copycats.FENCE or (blockName.startswith("minecraft:") and blockName.endswith("_fence"))


def _fenceConnects(pos, dimensionId, side):
    neighbor = _offset(pos, side)
    name = _nameAt(neighbor, dimensionId)
    if name == "minecraft:air":
        return False
    if _isFence(name):
        return True
    if isFenceGate(name):
        return Copycats.gateInLine(_states(neighbor, dimensionId), side)
    if isConnectionException(name):
        return False
    return bool(isFaceSturdy(neighbor, dimensionId, Copycats.OPPOSITE[side], name))


def _fenceStates(pos, dimensionId):
    return {Copycats.SIDE_STATES[side]: _fenceConnects(pos, dimensionId, side) for side in _SIDES}


def _refreshFence(pos, dimensionId):
    states = _states(pos, dimensionId)
    wanted = _fenceStates(pos, dimensionId)
    if all(states.get(key) == value for key, value in wanted.items()):
        return
    states = dict(states)
    states.update(wanted)
    _setStates(pos, dimensionId, states)


def _signal(pos, dimensionId):
    return (compFactory.CreateRedStone(levelId).GetStrength(tuple(pos), dimensionId) or 0) > 0


def _playGateSound(pos, dimensionId, opened):
    center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
    playWorldSound("open.fence_gate" if opened else "close.fence_gate", center, dimensionId, 1.0, 1.0)


def _refreshGate(pos, dimensionId, power=False):
    states = _states(pos, dimensionId)
    facing = states.get(Copycats.CARDINAL_STATE)
    if facing not in Copycats.CLOCKWISE:
        return
    wanted = {Copycats.IN_WALL_STATE: any(isWall(_nameAt(_offset(pos, side), dimensionId))
                                          for side in Copycats.gateSides(facing))}
    opened = None
    if power:
        powered = _signal(pos, dimensionId)
        if powered != bool(states.get(Copycats.POWERED_STATE)):
            wanted[Copycats.POWERED_STATE] = powered
            wanted[Copycats.OPEN_STATE] = powered
            opened = powered if powered != bool(states.get(Copycats.OPEN_STATE)) else None
    if all(states.get(key) == value for key, value in wanted.items()):
        return
    states = dict(states)
    states.update(wanted)
    _setStates(pos, dimensionId, states)
    if opened is not None:
        _playGateSound(pos, dimensionId, opened)


def _flush():
    _flushScheduled[0] = False
    pending = list(_pending)
    _pending.clear()
    for dimensionId, pos in pending:
        shape = _shapeAt(pos, dimensionId)
        if shape == Copycats.FENCE:
            _refreshFence(pos, dimensionId)
        elif shape == Copycats.FENCE_GATE:
            _refreshGate(pos, dimensionId)


def _schedule(pos, dimensionId):
    _pending.add((dimensionId, tuple(pos)))
    if not _flushScheduled[0]:
        _flushScheduled[0] = True
        compFactory.CreateGame(levelId).AddTimer(REFRESH_DELAY, _flush)


def _onNeighborChanged(args):
    if args.get("blockName") not in (Copycats.FENCE, Copycats.FENCE_GATE):
        return
    if args.get("neighborPosY") != args.get("posY"):
        return
    _schedule((args["posX"], args["posY"], args["posZ"]), args.get("dimensionId", 0))


def _onStrengthChanged(args):
    if args.get("blockName") != Copycats.FENCE_GATE:
        return
    _refreshGate((args["posX"], args["posY"], args["posZ"]), args.get("dimensionId", 0), power=True)


def _useGate(ctx):
    if ctx.handItemName in _WRENCHES:
        return False
    if ctx.sneaking and not ctx.isEmpty:
        return False
    if not checkCooldown(ctx.playerId, ctx.blockPos):
        return True
    states = _states(ctx.blockPos, ctx.dimensionId)
    behind = horizontalPlacementFacing({"entityId": ctx.playerId})
    playerFacing = Copycats.OPPOSITE.get(behind, "north") if behind else "north"
    toggled = Copycats.gateToggled(states, playerFacing)
    _setStates(ctx.blockPos, ctx.dimensionId, toggled)
    _playGateSound(ctx.blockPos, ctx.dimensionId, bool(toggled.get(Copycats.OPEN_STATE)))
    return True


def _isStackUse(ctx):
    return ctx.handItemName in (Copycats.SLAB, Copycats.BOARD)


def _stack(ctx):
    face = Copycats.faceName(ctx.clickedFace)
    if face is None:
        return False
    click = (ctx.clickX, ctx.clickY, ctx.clickZ)
    target = _offset(ctx.blockPos, face)
    found = Copycats.stackTarget(ctx.blockName, _states(ctx.blockPos, ctx.dimensionId), _nameAt(target, ctx.dimensionId),
                        _states(target, ctx.dimensionId), ctx.handItemName, face, click, ctx.sneaking)
    if found is None:
        return False
    adjacent, states = found
    pos = target if adjacent else ctx.blockPos
    if not _setStates(pos, ctx.dimensionId, states):
        return False
    playBlockPlaceSound(pos, ctx.handItemName, dimensionId=ctx.dimensionId)
    if not _isCreativeMode(ctx.playerId):
        count = int((ctx.handItem or {}).get("count", 1) or 1)
        compFactory.CreateItem(ctx.playerId).SetInvItemNum(ctx.selectSlot, max(count - 1, 0))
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


def registerCopycats(ctx):
    registerShapes()
    setShapeSneakWrench(Copycats.BOARD, _boardSneakWrench)
    for shape in (Copycats.SLAB, Copycats.BEAM, Copycats.VERTICAL_STEP, Copycats.BOARD, Copycats.FENCE):
        _placementClass(shape)
    onBlock(Copycats.FENCE_GATE)(_useGate)
    onMatch(_isStackUse, priority=STACK_PRIORITY)(_stack)
    listenServerEvent("EntityPlaceBlockAfterServerEvent", _onPlaced)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    listenServerEvent("BlockStrengthChangedServerEvent", _onStrengthChanged)
    _registerTransforms(ctx)
