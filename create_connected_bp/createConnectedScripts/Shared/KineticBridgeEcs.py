# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Behaviour, Component, Field
from ..CreateSDK.Wrench import IWrenchable, WrenchResult
from . import KineticBridge


class CreateConnectedKineticBridgeComponent(Component):
    setting = Field(default=KineticBridge.DEFAULT_SETTING, persistent=True, synced=True)
    facing = Field(default=-1)


class CreateConnectedKineticBridgeDestinationComponent(Component):
    facing = Field(default=-1)


class CreateConnectedKineticBridgeWrench(Behaviour, IWrenchable):

    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.PASS_THROUGH


class CreateConnectedKineticBridgeDestinationWrench(Behaviour, IWrenchable):

    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        from ..Server.KineticBridge import wrenchDestination
        return WrenchResult.HANDLED if wrenchDestination(self._entity, playerId) else WrenchResult.PASS_THROUGH


def _named(entry):
    return getattr(entry[0], "__name__", entry[0])


def _frontConnections(ext):
    connect = ext.Connect()
    for facing, offset in enumerate(KineticBridge.OFFSETS):
        connect = connect.facing(facing).addSimple(*offset).done()
    return connect.build()


def registerBlocks(ext):
    from ..CreateSDK.Config import CreateBlockInitComponent

    ext.registerComponent(CreateConnectedKineticBridgeComponent)
    ext.registerComponent(CreateConnectedKineticBridgeDestinationComponent)
    common = [("SixFacingComponent",), ("NetworkComponent",), ("RPMComponent",), ("ParticleEffectComponent", 0.75, 0.65)]
    backShaft = [entry for entry in CreateBlockInitComponent["create:encased_fan"]
                 if _named(entry) == "ShaftConnectComponent"]
    ext.registerBlock(KineticBridge.BRIDGE,
                      components=common + [("StressConsumerComponent",
                                            KineticBridge.stressMultiplier(KineticBridge.DEFAULT_SETTING))]
                      + backShaft + [(CreateConnectedKineticBridgeComponent,)],
                      behaviours=[(CreateConnectedKineticBridgeWrench,)])
    ext.registerBlock(KineticBridge.DESTINATION,
                      components=common + [("StressProducerComponent", 0.0, 0.0),
                                           ("ShaftConnectComponent", _frontConnections(ext)),
                                           (CreateConnectedKineticBridgeDestinationComponent,)],
                      behaviours=[(CreateConnectedKineticBridgeDestinationWrench,)])


def registerPaletteBlockPoses(ctx):
    if ctx.hasCapability("contraption_palette_block_poses"):
        ctx.ext.contraptions.registerPaletteBlockPose([KineticBridge.BRIDGE, KineticBridge.DESTINATION],
                                                      "create:creative_motor")


def _onSetSetting(blockPos, dimensionId, value, playerId):
    from ..Server.KineticBridge import setSetting
    return setSetting(blockPos, dimensionId, value)


def _sideActive(view, side):
    return KineticBridge.valueBoxSide(KineticBridge.facingFromAux(view.aux), side)


def registerValueBoxes(ext):
    if not ext.hasCapability("value_box_scroll"):
        return
    boxes = ext.valueBoxes
    extra = {"rowLabel": KineticBridge.ROW_LABEL} if ext.hasCapability("value_box_row_label") else {}
    impact = boxes.box(
        "stress_impact", boxes.SCROLL, location=(8, 8, 15.5), sideActive=_sideActive,
        bounds=(0, KineticBridge.MAX_SETTING), title=KineticBridge.TITLE,
        text=KineticBridge.formatMultiplier, readout=KineticBridge.formatMultiplier, hit=boxes.HIT_SLOT,
        value=lambda view: view.value(KineticBridge.COMPONENT, "setting", KineticBridge.DEFAULT_SETTING),
        default=KineticBridge.DEFAULT_SETTING, onSet=_onSetSetting, **extra)
    boxes.register([KineticBridge.BRIDGE], [impact])
