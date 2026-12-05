# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Behaviour, Component, Field
from ..CreateSDK.LeverComponents import AnalogLeverComponent
from ..CreateSDK.Wrench import IWrenchable, WrenchResult
from .LinkedTransmitters import ANALOG_LEVER, BLOCKS


class CreateConnectedLinkedTransmitterComponent(Component):
    freqFirst = Field(default="", persistent=True, synced=True)
    freqLast = Field(default="", persistent=True, synced=True)
    pressTicks = Field(default=0, persistent=True)
    face = Field(default="", synced=True)
    facing = Field(default="", synced=True)
    locked = Field(default=False, synced=True)


class CreateConnectedLinkedTransmitterWrench(Behaviour, IWrenchable):
    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        from ..Server.LinkedTransmitters import wrenchRevert
        wrenchRevert(self._entity, playerId, False)
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        from ..Server.LinkedTransmitters import wrenchRevert
        wrenchRevert(self._entity, playerId, True)
        return WrenchResult.HANDLED


def registerBlocks(ext):
    ext.registerComponent(CreateConnectedLinkedTransmitterComponent)
    for block in BLOCKS:
        components = [(CreateConnectedLinkedTransmitterComponent,)]
        if block == ANALOG_LEVER:
            components.insert(0, (AnalogLeverComponent,))
        ext.registerBlock(block, components=components, behaviours=[(CreateConnectedLinkedTransmitterWrench,)])
