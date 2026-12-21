# -*- coding: utf-8 -*-

from ..Shared import KineticBattery, KineticBridge
from ..Shared.InvertedTransmissions import BASE_BLOCKS, INVERTED_CLUTCH, chargedFor
from . import Mechanics


def refresh(name, pos, dimension, fields):
    pos, fields = tuple(pos), fields or {}
    if name in BASE_BLOCKS:
        return _refreshInverted(name, pos, dimension)
    bridge = name == KineticBridge.BRIDGE and Mechanics.SETTING in fields
    battery = name == KineticBattery.KINETIC_BATTERY and (Mechanics.CHARGE in fields or Mechanics.DISCHARGE in fields)
    if not bridge and not battery:
        return False
    from ..CreateSDK.ServerKinetics import ServerWorld

    entity = ServerWorld().getEntityByPos(pos, dimension)
    if entity is None or not entity.active or entity.blockName != name:
        return False
    if battery:
        return Mechanics.refreshWorldBattery(entity)
    if entity.getComponent(KineticBridge.COMPONENT) is None:
        return False
    from ..Server.KineticBridge import _applyStress

    _applyStress(entity)
    return True


def _refreshInverted(name, pos, dimension):
    from ..Server import InvertedTransmissions as World

    block = World.compFactory.CreateBlockInfo(World.levelId).GetBlockNew(pos, dimension) or {}
    entity = World.ServerWorld().getEntityByPos(pos, dimension)
    if block.get("name") != name or (entity is not None and entity.blockName != name):
        return False
    World._onPlaced({"blockName": name, "posX": pos[0], "posY": pos[1], "posZ": pos[2], "dimension": dimension})
    rpm = entity.getComponent("RPMComponent") if entity is not None and name == INVERTED_CLUTCH else None
    if rpm is not None:
        states = World.compFactory.CreateBlockState(World.levelId).GetBlockStates(pos, dimension) or {}
        charged = chargedFor(World._signalAt(pos, dimension))
        if bool(rpm.clutchPowered) != charged and states.get(Mechanics.CHARGED) == charged:
            World._setClutchCharged(pos, dimension, charged, not charged)
    return True
