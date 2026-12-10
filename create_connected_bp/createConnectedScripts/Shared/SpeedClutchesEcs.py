# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Component, Field
from . import SpeedClutches

_AXIS_OFFSETS = {"y": ((0, 1, 0), (0, -1, 0)), "z": ((0, 0, 1), (0, 0, -1)), "x": ((1, 0, 0), (-1, 0, 0))}


class CreateConnectedSpeedClutchComponent(Component):
    threshold = Field(default=SpeedClutches.DEFAULT_THRESHOLD, persistent=True, synced=True)
    direction = Field(default=SpeedClutches.DEFAULT_DIRECTION, persistent=True, synced=True)
    uncoupled = Field(default=False, synced=True)


def _axisConnect():
    from ..CreateSDK.KineticConnect import Connect

    builder = Connect()
    for facing, axis in enumerate(SpeedClutches.AXIS_OF):
        builder = builder.facing(facing)
        for offset in _AXIS_OFFSETS[axis]:
            builder = builder.addSimple(*offset)
        builder = builder.done()
    return builder.build()


def blockComponents():
    from ..CreateSDK.Components import (NetworkComponent, ParticleEffectComponent, RPMComponent, ShaftConnectComponent,
                                        SixFacingComponent, StressTransmitterComponent)

    return [(SixFacingComponent,), (NetworkComponent,), (RPMComponent,), (ParticleEffectComponent, 0.225, 0.35),
            (StressTransmitterComponent,), (ShaftConnectComponent, _axisConnect()),
            (CreateConnectedSpeedClutchComponent,)]


def registerBlocks(ext):
    from ..CreateSDK.Config import CreateBlockBehaviours

    ext.registerComponent(CreateConnectedSpeedClutchComponent)
    for name in SpeedClutches.BLOCKS:
        ext.registerBlock(name, components=blockComponents(),
                          behaviours=list(CreateBlockBehaviours.get("create:clutch", ())))


def facingOf(entity):
    six = entity.getComponent("SixFacingComponent")
    return six.facing if six is not None and 0 <= six.facing <= 5 else -1


def _sideActive(view, side):
    facing = view.value("SixFacingComponent", "facing", -1)
    return 0 <= facing <= 5 and SpeedClutches.AXIS_OF[side] != SpeedClutches.AXIS_OF[facing]


def _onSetThreshold(blockPos, dimensionId, value, playerId):
    from ..Server.SpeedClutches import setSetting
    return setSetting(blockPos, dimensionId, "threshold", SpeedClutches.clampThreshold(value))


def _onSetDirection(blockPos, dimensionId, value, playerId):
    from ..Server.SpeedClutches import setSetting
    direction = SpeedClutches.CLOCKWISE if value < 0 else SpeedClutches.COUNTER_CLOCKWISE
    return setSetting(blockPos, dimensionId, "direction", direction)


def registerValueBoxes(ext):
    if not ext.hasCapability("value_box_scroll"):
        return
    boxes = ext.valueBoxes
    component = SpeedClutches.COMPONENT
    threshold = boxes.box(
        "speed_threshold", boxes.SCROLL, location=(8, 8, 15.5), sideActive=_sideActive,
        bounds=(-SpeedClutches.MAX_SPEED, SpeedClutches.MAX_SPEED), title=SpeedClutches.THRESHOLD_TITLE,
        text=SpeedClutches.thresholdText, readout=SpeedClutches.thresholdReadout, hit=boxes.HIT_SLOT,
        value=lambda view: view.value(component, "threshold", SpeedClutches.DEFAULT_THRESHOLD),
        default=SpeedClutches.DEFAULT_THRESHOLD, onSet=_onSetThreshold)
    boxes.register([SpeedClutches.CENTRIFUGAL], [threshold])
    direction = boxes.box(
        "rotation_direction", boxes.SCROLL, location=(8, 8, 15.5), sideActive=_sideActive,
        bounds=(SpeedClutches.CLOCKWISE, SpeedClutches.COUNTER_CLOCKWISE), title=SpeedClutches.DIRECTION_TITLE,
        text=SpeedClutches.directionText, readout=SpeedClutches.directionReadout, hit=boxes.HIT_SLOT,
        value=lambda view: view.value(component, "direction", SpeedClutches.DEFAULT_DIRECTION),
        default=SpeedClutches.DEFAULT_DIRECTION, onSet=_onSetDirection)
    boxes.register([SpeedClutches.FREEWHEEL], [direction])
