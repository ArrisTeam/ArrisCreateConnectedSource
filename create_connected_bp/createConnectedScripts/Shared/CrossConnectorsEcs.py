# -*- coding: utf-8 -*-

from ..CreateSDK.CrossConnectorWrench import WrenchableBehaviour
from ..CreateSDK.Wrench import WrenchResult
from . import CrossConnectors


class CreateConnectedConnectorWrench(WrenchableBehaviour):
    def onWrenched(self, clickedFace, playerId, **kwargs):
        result = super(CreateConnectedConnectorWrench, self).onWrenched(clickedFace, playerId, **kwargs)
        if result == WrenchResult.PASS_THROUGH:
            entity = self._entity
            blockPos, dimensionId = tuple(entity.blockPos), entity.dimensionId

            def afterTurn(oldStates, newStates):
                from ..Server.CrossConnectors import relink
                relink(blockPos, dimensionId, [states.get(CrossConnectors.AXIS_STATE) for states in (oldStates, newStates)])

            entity._afterWrenchRotate = afterTurn
        return result


class CreateConnectedEncasedConnectorWrench(CreateConnectedConnectorWrench):
    def onSneakWrenched(self, playerId, **kwargs):
        from ..Server.CrossConnectors import uncase
        uncase(self._entity)
        return WrenchResult.HANDLED


def registerBlocks(ext):
    from ..CreateSDK.Components import ThreeFacingComponent

    for name in CrossConnectors.BLOCKS:
        encased = name in CrossConnectors.ENCASED
        wrench = CreateConnectedEncasedConnectorWrench if encased else CreateConnectedConnectorWrench
        ext.registerBlock(name, components=[(ThreeFacingComponent,)], behaviours=[(wrench,)])


def axisOf(entity):
    three = entity.getComponent("ThreeFacingComponent")
    if three is None or not 0 <= three.facing <= 5:
        return None
    return CrossConnectors.AXIS_OF[three.facing]


def _pickBoxes(view):
    axis = axisOf(view.entity) if view.entity is not None else None
    return CrossConnectors.pickBoxes(axis) if axis is not None else None


def registerPickBoxes(side):
    from ..CreateSDK import PickBoxes

    getattr(PickBoxes, side).register(CrossConnectors.CROSS_CONNECTOR, _pickBoxes)
