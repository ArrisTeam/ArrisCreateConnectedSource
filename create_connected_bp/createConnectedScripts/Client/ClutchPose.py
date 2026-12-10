# -*- coding: utf-8 -*-

from ..CreateSDK.ClientKinetics import PlacementRules, getBlockStatesFromAux
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import SpeedClutches

compFactory = clientApi.GetEngineCompFactory()


class ClutchPose(PlacementRules):
    def onLoad(self, pos, auxData):
        states = getBlockStatesFromAux(self.BLOCK_ID, auxData) or {}
        name = states.get("minecraft:facing_direction")
        if name not in SpeedClutches.FACE_NAMES:
            return
        face, xRot, zRot = SpeedClutches.clutchPose(SpeedClutches.FACE_NAMES.index(name))
        blockInfo = compFactory.CreateBlockInfo(levelId)
        blockInfo.SetBlockEntityMolangValue(pos, "variable.x_rot_agree", float(xRot))
        blockInfo.SetBlockEntityMolangValue(pos, "variable.z_rot_agree", float(zRot))
        blockInfo.SetBlockEntityMolangValue(pos, "variable.block_face", float(face))


def facingOf(entity):
    six = entity.getComponent("SixFacingComponent")
    return six.facing if six is not None and 0 <= six.facing <= 5 else -1


def channels(entity, rpms):
    facing = facingOf(entity)
    if facing < 0:
        return tuple(-value for value in rpms)
    return SpeedClutches.clutchChannels(facing, rpms)


def phases(entity):
    facing = facingOf(entity)
    if facing < 0:
        return None
    return (("variable.z_rotation", SpeedClutches.clutchPhase(facing, tuple(entity.blockPos))),)
