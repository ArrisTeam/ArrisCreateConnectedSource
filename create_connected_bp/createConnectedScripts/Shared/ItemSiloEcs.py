# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Behaviour
from ..CreateSDK.VaultComponents import ItemVaultComponent
from ..CreateSDK.Wrench import IWrenchable, WrenchResult
from .ItemSilo import SILO


class CreateConnectedItemSiloComponent(ItemVaultComponent):
    pass


class CreateConnectedItemSiloWrench(Behaviour, IWrenchable):

    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.PASS_THROUGH


def registerBlocks(ext):
    ext.registerComponent(CreateConnectedItemSiloComponent)
    ext.registerBlock(SILO, components=[(CreateConnectedItemSiloComponent,)], behaviours=[(CreateConnectedItemSiloWrench,)])
