# -*- coding: utf-8 -*-

from ..CreateSDK.SplitShafts import client as splitShafts
from ..Shared import SpeedClutches
from ..Shared.SpeedClutchesEcs import facingOf, registerBlocks, registerValueBoxes
from . import ClutchPose, KineticPhases


class CentrifugalClutchPose(ClutchPose.ClutchPose):
    BLOCK_ID = SpeedClutches.CENTRIFUGAL


class FreewheelClutchPose(ClutchPose.ClutchPose):
    BLOCK_ID = SpeedClutches.FREEWHEEL


def _modifier(entity, face, sourceFace):
    comp = entity.getComponent(SpeedClutches.COMPONENT)
    facing = facingOf(entity)
    if comp is None or facing < 0:
        return 1.0
    return SpeedClutches.modifier(facing, bool(comp.uncoupled), face)


def registerSpeedClutchesClient(ctx):
    registerBlocks(ctx.ext)
    registerValueBoxes(ctx.ext)
    for name in SpeedClutches.BLOCKS:
        splitShafts.register(name, _modifier, channels=ClutchPose.channels, watch=(SpeedClutches.COMPONENT,))
        KineticPhases.register(name, ClutchPose.phases)
