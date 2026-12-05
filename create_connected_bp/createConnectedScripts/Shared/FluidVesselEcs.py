# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Behaviour, Field
from ..CreateSDK.FluidTanks import FluidHandlerBehaviour, FluidTankComponent
from ..CreateSDK.Wrench import IWrenchable, WrenchResult
from .FluidVessel import BLOCKS, CREATIVE_VESSEL


class CreateConnectedFluidVesselComponent(FluidTankComponent):
    axis = Field(default="", persistent=True, synced=True)

    def isCreative(self):
        entity = self._entity
        return entity is not None and getattr(entity, "blockName", "") == CREATIVE_VESSEL


class CreateConnectedFluidVesselWrench(Behaviour, IWrenchable):
    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        from ..Server.FluidVessel import toggleWindows
        toggleWindows(self._entity)
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.PASS_THROUGH


def registerBlocks(ext):
    ext.registerComponent(CreateConnectedFluidVesselComponent)
    for block in BLOCKS:
        ext.registerBlock(block, components=[(CreateConnectedFluidVesselComponent,)],
                          behaviours=[(CreateConnectedFluidVesselWrench,), (FluidHandlerBehaviour,)])
