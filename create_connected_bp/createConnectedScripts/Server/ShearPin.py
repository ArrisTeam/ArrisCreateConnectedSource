# -*- coding: utf-8 -*-

import random

from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.ServerPlacements import ShaftPlacement
from ..CreateSDK.WorldEffects import blockDestroyParticle, particleAt, playBlockBreakSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import ShearPin
from ..Shared.ShearPinEcs import registerBlocks
from . import Advancements, NetworkPresence

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 512


class ShearPinPlacement(ShaftPlacement):
    BLOCK_ID = ShearPin.SHEAR_PIN


def _shear(entity):
    blockPos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    blockComp = compFactory.CreateBlockInfo(levelId)
    block = blockComp.GetBlockNew(blockPos, dimensionId) or {}
    if block.get("name") != ShearPin.SHEAR_PIN:
        return
    Advancements.awardOwner(entity)
    blockDestroyParticle(dimensionId, blockPos, ShearPin.SHEAR_PIN, block.get("aux", 0))
    blockComp.SetBlockNew(blockPos, {"name": "minecraft:air"}, 0, dimensionId)
    playBlockBreakSound(blockPos, ShearPin.SHEAR_PIN, dimensionId=dimensionId)
    for _ in range(ShearPin.SMOKE_COUNT):
        offset = [random.uniform(-ShearPin.SMOKE_SPREAD, ShearPin.SMOKE_SPREAD) for _ in range(3)]
        particleAt(dimensionId, (blockPos[0] + 0.5 + offset[0], blockPos[1] + 0.5 + offset[1],
                                 blockPos[2] + 0.5 + offset[2]), ShearPin.SMOKE_PARTICLE)


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedShearPinSystem(System):
        requiredComponents = [ShearPin.COMPONENT, "NetworkComponent"]

        def __init__(self, world):
            super(CreateConnectedShearPinSystem, self).__init__(world)
            self._pending = {}

        def onEntityRemoved(self, entity):
            self._pending.pop(entity.id, None)
            super(CreateConnectedShearPinSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            self._pending.pop(entity.id, None)
            super(CreateConnectedShearPinSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            for entity in list(self._matchedEntities):
                if not entity.active:
                    continue
                overstressed = bool(entity.getComponent("NetworkComponent").overStressed)
                if not overstressed and entity.id not in self._pending:
                    continue
                pending, shear = ShearPin.countdown(self._pending.get(entity.id), overstressed,
                                                    random.randint(0, ShearPin.RANDOM_DELAY - 1))
                if shear and NetworkPresence.isAwaited(entity):
                    pending, shear = 0, False
                if pending is None:
                    self._pending.pop(entity.id, None)
                else:
                    self._pending[entity.id] = pending
                if shear:
                    _shear(entity)


def registerShearPin(ctx):
    registerBlocks(ctx.ext)
    _registerSystem()
