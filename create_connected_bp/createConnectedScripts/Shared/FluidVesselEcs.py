# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Behaviour, Field
from ..CreateSDK.FluidTanks import FluidHandlerBehaviour, FluidTankComponent
from ..CreateSDK.Wrench import IWrenchable, WrenchResult
from . import FluidVessel
from .FluidVessel import BLOCKS, CREATIVE_VESSEL


class CreateConnectedFluidVesselComponent(FluidTankComponent):
    axis = Field(default="", persistent=True, synced=True)

    def isCreative(self):
        entity = self._entity
        return entity is not None and getattr(entity, "blockName", "") == CREATIVE_VESSEL


    def _boilerAxis(self):
        axis = self.axis
        if isinstance(axis, dict):
            axis = axis.get("__value__")
        return axis if axis in FluidVessel.AXES else FluidVessel.AXES[0]

    def boilerCells(self, ctrlPos):
        return FluidVessel.boilerCells(self._boilerAxis(), ctrlPos, max(1, self.width), max(1, self.height))

    def boilerHeatCells(self, ctrlPos):
        return FluidVessel.heatCells(self._boilerAxis(), ctrlPos, max(1, self.width), max(1, self.height))

    def boilerActiveHeat(self, total):
        return FluidVessel.activeHeat(total)

    def boilerStressMultiplier(self):
        return 0.0 if self.isCreative() else FluidVessel.STRESS_MULTIPLIER

    def boilerGaugeAnchor(self, ctrlPos, width, height):
        return FluidVessel.gaugeAnchor(self._boilerAxis(), ctrlPos, width, height)

    def showsBoilerGoggles(self):
        return not self.isCreative()


class CreateConnectedFluidVesselWrench(Behaviour, IWrenchable):
    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        from ..Server.FluidVessel import toggleWindows
        toggleWindows(self._entity)
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.PASS_THROUGH


def registerBlocks(ext, onAttachmentsChanged=None, gaugeSystem=None):
    from ..CreateSDK.BoilerHosts import register as registerBoilerHost

    ext.registerComponent(CreateConnectedFluidVesselComponent)
    registerBoilerHost(BLOCKS, "CreateConnectedFluidVesselComponent", onAttachmentsChanged, gaugeSystem)
    for block in BLOCKS:
        ext.registerBlock(block, components=[(CreateConnectedFluidVesselComponent,)],
                          behaviours=[(CreateConnectedFluidVesselWrench,), (FluidHandlerBehaviour,)])
