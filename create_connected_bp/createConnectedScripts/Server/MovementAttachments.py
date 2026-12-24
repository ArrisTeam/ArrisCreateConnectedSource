# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..Shared import CrankWheel, KineticBridge

FACING_STATE = "minecraft:facing_direction"
BLOCKS = (KineticBridge.BRIDGE, KineticBridge.DESTINATION) + tuple(sorted(CrankWheel.WHEELS))


def _attached(cell):
    facing = cell.states.get(FACING_STATE)
    if cell.blockName not in BLOCKS or facing not in KineticBridge.FACE_NAMES:
        return None
    toward = KineticBridge.FACE_NAMES.index(facing)
    if cell.blockName != KineticBridge.BRIDGE:
        toward = KineticBridge.opposite(toward)
    return True if KineticBridge.FACE_NAMES[toward] == cell.direction else None


def registerMovementAttachments(ctx):
    if not ctx.hasCapability("contraption_movement_checks"):
        return
    result = ctx.ext.contraptions.registerMovementChecks(list(BLOCKS), attached=_attached)
    if not (result or {}).get("ok"):
        diagnostic("movement attachments not registered: %s" % (result or {}).get("error"))
