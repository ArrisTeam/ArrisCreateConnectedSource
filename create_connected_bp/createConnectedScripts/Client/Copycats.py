# -*- coding: utf-8 -*-

from ..CreateSDK.ClientFluidUse import _isSneaking, registerBlocks, registerItemUseOnInterceptor
from ..CreateSDK.ClientKinetics import getBlockStatesFromAux
from ..CreateSDK.Copycats import addShape
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import Copycats

compFactory = clientApi.GetEngineCompFactory()
_WRENCHES = ("create:wrench",)


def _blockAt(pos):
    block = compFactory.CreateBlockInfo(levelId).GetBlock(tuple(pos))
    if not block:
        return "minecraft:air", {}
    name, aux = block[0], block[1]
    return name, getBlockStatesFromAux(name, aux) or {}


def _intercept(args):
    blockName = args.get("blockName", "")
    face = Copycats.faceName(args.get("face"))
    if face is None:
        return False
    item = compFactory.CreateItem(clientApi.GetLocalPlayerId()).GetCarriedItem() or {}
    itemName = item.get("newItemName", "") if item.get("count", 0) > 0 else ""
    if not itemName or itemName in _WRENCHES:
        return False
    sneaking = _isSneaking()
    if blockName == Copycats.FENCE_GATE and not sneaking:
        return True
    if itemName not in (Copycats.SLAB, Copycats.BOARD):
        return False
    pos = (args.get("x", 0), args.get("y", 0), args.get("z", 0))
    clicked = _blockAt(pos)
    target = _blockAt(tuple(pos[i] + Copycats.NORMALS[face][i] for i in range(3)))
    click = (float(args.get("clickX", 0.5) or 0.0), float(args.get("clickY", 0.5) or 0.0),
             float(args.get("clickZ", 0.5) or 0.0))
    return Copycats.stackTarget(clicked[0], clicked[1], target[0], target[1], itemName, face, click, sneaking) is not None


def _itemCounter(shape):
    return lambda states: Copycats.itemCount(shape, states)


def registerCopycatsClient(ctx):
    for shape in Copycats.SHAPES:
        addShape(shape, itemCount=_itemCounter(shape), states=Copycats.appearanceStates(shape))
    registerItemUseOnInterceptor(_intercept)
    registerBlocks([Copycats.FENCE_GATE])
