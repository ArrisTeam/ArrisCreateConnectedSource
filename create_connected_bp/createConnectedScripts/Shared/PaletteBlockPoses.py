# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from . import Brake, Gearboxes, InvertedTransmissions, KineticBattery, LinkedTransmitters, OverstressClutch, ShearPin, SpeedClutches

BORROWED = {
    "create:shaft": (Brake.BRAKE, OverstressClutch.OVERSTRESS_CLUTCH, InvertedTransmissions.INVERTED_CLUTCH,
                     InvertedTransmissions.INVERTED_GEARSHIFT, ShearPin.SHEAR_PIN),
    "create:gearbox_vertical": (Gearboxes.VERTICAL_PARALLEL, Gearboxes.VERTICAL_BRASS),
    "create:analog_lever": (LinkedTransmitters.ANALOG_LEVER,),
}
SIX_WAY = SpeedClutches.BLOCKS + (KineticBattery.KINETIC_BATTERY,)


def sixWayPose(states):
    facing = states.get("minecraft:facing_direction")
    if facing not in SpeedClutches.FACE_NAMES:
        return None
    _blockFace, xRot, zRot = SpeedClutches.clutchPose(SpeedClutches.FACE_NAMES.index(facing))
    return xRot, 0, zRot


def registerPaletteBlockPoses(ctx):
    poses = [(list(blocks), source) for source, blocks in sorted(BORROWED.items())] + [(list(SIX_WAY), sixWayPose)]
    for blocks, pose in poses:
        result = ctx.ext.contraptions.registerPaletteBlockPose(blocks, pose)
        if not (result or {}).get("ok"):
            diagnostic("palette block pose not registered: %s %s" % (blocks[0], (result or {}).get("error")))
