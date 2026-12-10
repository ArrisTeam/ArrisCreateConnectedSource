# -*- coding: utf-8 -*-

from ..CreateSDK.CrossConnectorWrench import WrenchableBehaviour
from ..CreateSDK.Wrench import WrenchResult
from . import CrossConnectors


class CreateConnectedEncasedConnectorWrench(WrenchableBehaviour):
    def onSneakWrenched(self, playerId, **kwargs):
        from ..Server.CrossConnectors import uncase
        uncase(self._entity)
        return WrenchResult.HANDLED


def registerBlocks(ext):
    from ..CreateSDK.Components import ThreeFacingComponent

    for name in CrossConnectors.BLOCKS:
        wrench = CreateConnectedEncasedConnectorWrench if name in CrossConnectors.ENCASED else WrenchableBehaviour
        ext.registerBlock(name, components=[(ThreeFacingComponent,)], behaviours=[(wrench,)])


def axisOf(entity):
    three = entity.getComponent("ThreeFacingComponent")
    if three is None or not 0 <= three.facing <= 5:
        return None
    return CrossConnectors.AXIS_OF[three.facing]
