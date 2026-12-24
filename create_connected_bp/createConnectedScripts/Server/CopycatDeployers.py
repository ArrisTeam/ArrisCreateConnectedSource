# -*- coding: utf-8 -*-

from ..CreateSDK.Copycats import PILLAR_AXIS_STATE, cycleAxis
from ..CreateSDK.KineticPlacement import getBlockStatesFromAux
from ..CreateSDK.LinkedTransmitterServer import playWorldSound
from ..CreateSDK.ServerCopycats import getCopycatManager
from ..CreateSDK.ServerPlacements import getAuxFromBlockStates
from ..CreateSDK.WorldEffects import playBlockPlaceSound
from ..Shared import Copycats
from .Copycats import isWrench, mergeStates, refreshConnections, toggleGate

_CYCLE_SOUND = "block.itemframe.add_item"


def _facing(ctx):
    return Copycats.OPPOSITE[Copycats.faceName(ctx.face)]


def _onDeployed(ctx):
    mergeStates(ctx.pos, ctx.dimensionId, Copycats.deployerPlacement(ctx.blockName, _facing(ctx)))
    refreshConnections(ctx.pos, ctx.dimensionId, placed=True)


def _center(pos):
    return pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5


def _applyMaterial(ctx, held):
    manager = getCopycatManager()
    accepted = manager.acceptMaterial(ctx.blockName, held["newItemName"], held.get("newAuxValue", 0), ctx.face)
    if accepted is None:
        return False
    current = manager.materialAt(ctx.dimensionId, ctx.pos)
    if current is None:
        if not ctx.take(1):
            return False
        if not manager.applyMaterialAt(ctx.dimensionId, ctx.pos, ctx.blockName, *accepted):
            ctx.give(dict(held, count=1))
            return False
        playBlockPlaceSound(_center(ctx.pos), accepted[0], dimensionId=ctx.dimensionId)
        return True
    name, axis = current["blockName"], current["axis"]
    if name != accepted[0] or axis is None:
        return False
    axis = cycleAxis(axis)
    states = dict(getBlockStatesFromAux(name, current["blockAux"]) or {})
    states[PILLAR_AXIS_STATE] = axis
    aux = getAuxFromBlockStates(name, states)
    if aux is None or not manager.replaceMaterialAt(ctx.dimensionId, ctx.pos, name, int(aux), axis):
        return False
    playWorldSound(_CYCLE_SOUND, _center(ctx.pos), ctx.dimensionId, 0.75, 0.95)
    return True


def _useOn(ctx):
    held = ctx.held()
    if held is not None and _applyMaterial(ctx, held):
        return True
    if ctx.blockName != Copycats.FENCE_GATE or (held is not None and isWrench(held["newItemName"])):
        return False
    toggleGate(ctx.pos, ctx.dimensionId, Copycats.deployerHeading(_facing(ctx)))
    return True


def registerCopycatDeployers(ctx):
    for shape in Copycats.SHAPES:
        ctx.ext.deployers.registerPlacedBlock(shape, _onDeployed)
        ctx.ext.deployers.registerBlockUse(shape, _useOn)
