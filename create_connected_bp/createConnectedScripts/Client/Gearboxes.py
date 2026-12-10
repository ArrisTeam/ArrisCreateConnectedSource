# -*- coding: utf-8 -*-

from ..CreateSDK.ClientGearboxes import GearboxVPlacement
from ..CreateSDK.SplitShafts import client as splitShafts
from ..Shared import Gearboxes
from ..Shared.GearboxesEcs import jeAxisOf, registerBlocks
from . import KineticPhases

FLAT_ENTITY_BLOCKS = (Gearboxes.PARALLEL, Gearboxes.BRASS)
SIX_WAY_BLOCKS = (Gearboxes.SIX_WAY, Gearboxes.VERTICAL_SIX_WAY)
SIX_WAY_PHASE_VARIABLES = ("variable.cc_phase_x", "variable.cc_phase_y", "variable.cc_phase_z")
FLAT_PHASE_VARIABLES = ("variable.x_rotation", "variable.y_rotation", "variable.z_rotation")


class VerticalParallelGearboxPlacement(GearboxVPlacement):
    BLOCK_ID = Gearboxes.VERTICAL_PARALLEL


class VerticalBrassGearboxPlacement(GearboxVPlacement):
    BLOCK_ID = Gearboxes.VERTICAL_BRASS


def _flips(entity):
    comp = entity.getComponent(Gearboxes.COMPONENT)
    if comp is None:
        return Gearboxes.DEFAULT_FLIPS
    try:
        return Gearboxes.flipsFromMask(int(comp.flips))
    except (TypeError, ValueError):
        return Gearboxes.DEFAULT_FLIPS


def _modifier(entity, face, sourceFace):
    return Gearboxes.modifier(entity.blockName, jeAxisOf(entity), _flips(entity), face, sourceFace)


def _worldAligned(entity, rpms):
    return Gearboxes.worldAlignedChannels(rpms)


def _vertical(entity, rpms):
    two = entity.getComponent("TwoFacingComponent")
    return Gearboxes.verticalChannels(two.axis if two is not None else "z", rpms)


def _channelsOf(blockName):
    kind, vertical = Gearboxes.BLOCKS[blockName]
    if vertical and kind != Gearboxes.KIND_SIX_WAY:
        return _vertical
    return _worldAligned


def _phasesWith(names):
    def phases(entity):
        return zip(names, Gearboxes.phases(tuple(entity.blockPos)))
    return phases


def registerGearboxesClient(ctx):
    registerBlocks(ctx.ext)
    for name in sorted(Gearboxes.BLOCKS):
        watch = (Gearboxes.COMPONENT,) if Gearboxes.BLOCKS[name][0] == Gearboxes.KIND_BRASS else ()
        splitShafts.register(name, _modifier, channels=_channelsOf(name), watch=watch)
    for name in FLAT_ENTITY_BLOCKS:
        KineticPhases.register(name, _phasesWith(FLAT_PHASE_VARIABLES))
    for name in SIX_WAY_BLOCKS:
        KineticPhases.register(name, _phasesWith(SIX_WAY_PHASE_VARIABLES))
