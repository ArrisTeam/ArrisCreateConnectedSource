# -*- coding: utf-8 -*-

import math
import time

from ..CreateSDK.AddonHooks import client as addonHooks
from ..CreateSDK.BuildPermission import mayBuild
from ..CreateSDK.ClientCopycats import clickReach, clip, current as currentPress, isTapPick, reachOrigin, reachSpan
from ..CreateSDK.ClientFluidUse import _isSneaking, registerBlocks, registerItemUseOnInterceptor
from ..CreateSDK.ClientKinetics import getBlockStatesFromAux
from ..CreateSDK.Copycats import addShape
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import Copycats

compFactory = clientApi.GetEngineCompFactory()
_AIR = "minecraft:air"
_REPEAT_SECONDS = 0.2
_SAME_SPOT = 1 / 32.0
_taken = {"at": 0.0, "press": None}


def _blockAt(pos):
    block = compFactory.CreateBlockInfo(levelId).GetBlock(tuple(pos))
    if not block:
        return _AIR, {}
    name, aux = block[0], block[1]
    return name, getBlockStatesFromAux(name, aux) or {}


def _beside(pos, face):
    return tuple(pos[index] + Copycats.NORMALS[face][index] for index in range(3))


def _isWrench(itemName):
    return itemName == "create:wrench" or bool(addonHooks.active and addonHooks.isWrench(itemName))


def _stacks(args, itemName, sneaking):
    pos, face = (args.get("x", 0), args.get("y", 0), args.get("z", 0)), Copycats.faceName(args.get("face"))
    clicked, target = _blockAt(pos), _blockAt(_beside(pos, face))
    click = (float(args.get("clickX", 0.5) or 0.0), float(args.get("clickY", 0.5) or 0.0),
             float(args.get("clickZ", 0.5) or 0.0))
    return Copycats.stackTarget(clicked[0], clicked[1], target[0], target[1], itemName, face, click, sneaking) is not None


def _boxesAt(pos, name, states):
    if name == _AIR:
        return []
    if name in Copycats.OUTLINES and states:
        return Copycats.OUTLINES[name](states)
    box = compFactory.CreateBlockInfo(levelId).GetBlockCollision(pos) or {}
    low, high = box.get("min"), box.get("max")
    if not low or not high or any(high[index] <= low[index] for index in range(3)):
        return []
    return [tuple(low[index] - pos[index] for index in range(3)) + tuple(min(high[index] - pos[index], 1.0) for index in range(3))]


def _distance(a, b):
    return math.sqrt(sum((a[index] - b[index]) ** 2 for index in range(3)))


def _firstHit(eye, direction, start, limit):
    pos = start
    while True:
        name, states = _blockAt(pos)
        origin = tuple(eye[index] - pos[index] for index in range(3))
        hit = clip(origin, direction, _boxesAt(pos, name, states))
        if hit is not None:
            return (pos, name, hit[0], hit[1]) if pos == start or _distance(origin, hit[0]) <= limit else None
        distance, face = Copycats.leavesCell(origin, direction)
        if distance > limit:
            return None
        pos = _beside(pos, face)


def _trueClick(args, itemName):
    pos, camera = (args.get("x"), args.get("y"), args.get("z")), compFactory.CreateCamera(levelId)
    pick, eye = (camera.GetChosen() if isTapPick() else camera.PickFacing()) or {}, camera.GetPosition()
    if not eye or (pick.get("x"), pick.get("y"), pick.get("z")) != pos:
        return args, True
    aimed = (pick["hitPosX"], pick["hitPosY"], pick["hitPosZ"])
    length = _distance(aimed, eye)
    if not length:
        return args, True
    found = _firstHit(eye, tuple((aimed[index] - eye[index]) / length for index in range(3)), pos,
                      reachSpan(eye, reachOrigin(), clickReach()))
    if found is None:
        return None, False
    cell, name, point, face = found
    click = dict(zip(("x", "y", "z", "clickX", "clickY", "clickZ"), cell + point), blockName=name, face=face)
    if cell != pos:
        if itemName not in Copycats.TRAITS:
            click["_appendData"] = {"blockName": name}
        return click, False
    return click, face == pick["face"] and _distance(tuple(pos[index] + point[index] for index in range(3)), aimed) < _SAME_SPOT


def _press():
    return currentPress() if currentPress else None


def _intercept(args):
    blockName = args.get("blockName", "")
    face = Copycats.faceName(args.get("face"))
    if face is None:
        return False
    item = compFactory.CreateItem(clientApi.GetLocalPlayerId()).GetCarriedItem() or {}
    itemName = item.get("newItemName", "") if item.get("count", 0) > 0 else ""
    if not itemName or _isWrench(itemName):
        return False
    sneaking = _isSneaking()
    if blockName == Copycats.FENCE_GATE and not sneaking:
        return True
    several = bool(clip) and blockName in Copycats.OUTLINES
    if itemName not in (Copycats.SHAPES if several else (Copycats.SLAB, Copycats.BOARD)):
        return False
    if _press() == _taken["press"] and 0.0 <= time.time() - _taken["at"] < _REPEAT_SECONDS:
        args["ret"] = True
        return False
    if not mayBuild(clientApi, clientApi.GetLocalPlayerId()):
        return False
    click, right = _trueClick(args, itemName) if several else (args, True)
    if click is None:
        args["ret"] = True
        return False
    if right and not _stacks(dict(args, **click), itemName, sneaking):
        return False
    args.update(click)
    _taken.update(at=time.time(), press=_press())
    return True


def _itemCounter(shape):
    return lambda states: Copycats.itemCount(shape, states)


def registerCopycatsClient(ctx):
    for shape in Copycats.SHAPES:
        addShape(shape, itemCount=_itemCounter(shape), states=Copycats.appearanceStates(shape))
    registerItemUseOnInterceptor(_intercept)
    registerBlocks([Copycats.FENCE_GATE])
    Copycats.registerPickBoxes(ctx, "client")
    Copycats.registerOpenableGate(ctx)
