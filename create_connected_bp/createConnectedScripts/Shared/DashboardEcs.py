# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Behaviour, Component, Field
from ..CreateSDK.Wrench import IWrenchable, WrenchResult
from .Dashboard import DASHBOARD


class CreateConnectedDashboardComponent(Component):
    line0 = Field(default="", persistent=True, synced=True)
    line1 = Field(default="", persistent=True, synced=True)
    line2 = Field(default="", persistent=True, synced=True)
    line3 = Field(default="", persistent=True, synced=True)
    color = Field(default="white", persistent=True, synced=True)
    glowing = Field(default=False, persistent=True, synced=True)
    facing = Field(default=-1, synced=True)
    open = Field(default=True, synced=True)


class CreateConnectedDashboardWrench(Behaviour, IWrenchable):

    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        from ..Server.Dashboard import toggleOpen
        toggleOpen(self._entity, playerId)
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.PASS_THROUGH


def lineFields():
    return ("line0", "line1", "line2", "line3")


def registerBlocks(ext):
    ext.registerComponent(CreateConnectedDashboardComponent)
    ext.registerBlock(DASHBOARD, components=[(CreateConnectedDashboardComponent,)],
                      behaviours=[(CreateConnectedDashboardWrench,)])
