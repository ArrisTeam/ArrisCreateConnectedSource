# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Behaviour, Component, Field
from ..CreateSDK.FilterSlots import FilteringBehaviour
from ..CreateSDK.Wrench import IWrenchable, WrenchResult
from .InventoryPorts import BRIDGE, BRIDGE_COMPONENT, PORT

onFilterDestroyed = None


def _notifyFilterDestroyed(callback, behaviour):
    if callback is not None:
        callback(behaviour)


class CreateConnectedInventoryPortComponent(Component):
    powered = Field(default=False, persistent=True)
    attached = Field(default=False)
    targetFace = Field(default=-1)


class CreateConnectedInventoryBridgeComponent(Component):
    powered = Field(default=False, persistent=True)
    axis = Field(default="", synced=True)
    attachedNegative = Field(default=False)
    attachedPositive = Field(default=False)
    negativeItem = Field(default="", synced=True)
    negativeAux = Field(default=0, synced=True)
    negativeData = Field(default="", synced=True)
    positiveItem = Field(default="", synced=True)
    positiveAux = Field(default=0, synced=True)
    positiveData = Field(default="", synced=True)


def _mirrorFilter(behaviour, prefix):
    entity = behaviour.entity
    comp = entity.getComponent(BRIDGE_COMPONENT) if entity else None
    if comp is None:
        return
    for field, value in ((prefix + "Item", behaviour.filterItem), (prefix + "Aux", behaviour.filterAux),
                         (prefix + "Data", behaviour.filterCustomData)):
        if getattr(comp, field) != value:
            setattr(comp, field, value)


class CreateConnectedBridgeNegativeFilter(FilteringBehaviour):

    def _syncDeployerDisplayMirror(self):
        _mirrorFilter(self, "negative")

    def destroy(self):
        _notifyFilterDestroyed(onFilterDestroyed, self)


class CreateConnectedBridgePositiveFilter(FilteringBehaviour):

    def _syncDeployerDisplayMirror(self):
        _mirrorFilter(self, "positive")

    def destroy(self):
        _notifyFilterDestroyed(onFilterDestroyed, self)


class CreateConnectedInventoryPortWrench(Behaviour, IWrenchable):

    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        from ..Server.InventoryPorts import wrenchPort
        wrenchPort(self._entity, clickedFace)
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.PASS_THROUGH


class CreateConnectedInventoryBridgeWrench(Behaviour, IWrenchable):

    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        from ..Server.InventoryBridges import wrenchBridge
        wrenchBridge(self._entity, clickedFace)
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.PASS_THROUGH


def registerBlocks(ext):
    ext.registerComponent(CreateConnectedInventoryPortComponent)
    ext.registerBlock(PORT, components=[(CreateConnectedInventoryPortComponent,)],
                      behaviours=[(CreateConnectedInventoryPortWrench,)])


def registerBridgeBlocks(ext):
    ext.registerComponent(CreateConnectedInventoryBridgeComponent)
    ext.registerBlock(BRIDGE, components=[(CreateConnectedInventoryBridgeComponent,)],
                      behaviours=[(CreateConnectedBridgeNegativeFilter,), (CreateConnectedBridgePositiveFilter,),
                                  (CreateConnectedInventoryBridgeWrench,)])
