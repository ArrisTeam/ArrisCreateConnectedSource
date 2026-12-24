# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Component, Field
from . import KineticBattery, SpeedClutches

_AXIS_OFFSETS = {"y": ((0, 1, 0), (0, -1, 0)), "z": ((0, 0, 1), (0, 0, -1)), "x": ((1, 0, 0), (-1, 0, 0))}


class CreateConnectedKineticBatteryComponent(Component):
    charge = Field(default=0.0, persistent=True)
    direction = Field(default=KineticBattery.DEFAULT_DIRECTION, persistent=True, synced=True)
    owner = Field(default="", persistent=True)
    shownCharge = Field(default=0.0, synced=True)
    loaded = Field(default=False, synced=True)
    level = Field(default=0, synced=True)
    discharging = Field(default=False, synced=True)


def _axisConnect():
    from ..CreateSDK.KineticConnect import Connect

    builder = Connect()
    for facing, axis in enumerate(KineticBattery.AXIS_OF):
        builder = builder.facing(facing)
        for offset in _AXIS_OFFSETS[axis]:
            builder = builder.addSimple(*offset)
        builder = builder.done()
    return builder.build()


def registerBlocks(ext):
    from ..CreateSDK.Components import (NetworkComponent, ParticleEffectComponent, RPMComponent, ShaftConnectComponent,
                                        SixFacingComponent, StressConsumerComponent, StressProducerComponent)
    from ..CreateSDK.Config import CreateBlockBehaviours

    ext.registerComponent(CreateConnectedKineticBatteryComponent)
    ext.registerBlock(KineticBattery.KINETIC_BATTERY, components=[
        (SixFacingComponent,), (NetworkComponent,), (RPMComponent,), (ParticleEffectComponent, 0.75, 0.65),
        (StressProducerComponent, KineticBattery.STRESS_CAPACITY, 0.0), (StressConsumerComponent, 0.0),
        (ShaftConnectComponent, _axisConnect()), (CreateConnectedKineticBatteryComponent,),
    ], behaviours=list(CreateBlockBehaviours.get("create:clutch", ())))


def facingOf(entity):
    six = entity.getComponent("SixFacingComponent")
    return six.facing if six is not None and 0 <= six.facing <= 5 else -1


def completeOf(comp):
    return KineticBattery.stageComplete(bool(comp.discharging), int(comp.level))


def _viewFacing(view):
    facing = view.value("SixFacingComponent", "facing", -1)
    return facing if 0 <= facing <= 5 else -1


def _sideActive(view, side):
    facing = _viewFacing(view)
    return facing >= 0 and KineticBattery.AXIS_OF[side] != KineticBattery.AXIS_OF[facing]


def _offset(view, side):
    facing = _viewFacing(view)
    if facing < 0 or KineticBattery.AXIS_OF[side] == KineticBattery.AXIS_OF[facing]:
        return None
    return KineticBattery.valueBoxOffset(facing, side)


def _onSetDirection(blockPos, dimensionId, value, playerId):
    from ..Server.KineticBattery import setDirection
    return setDirection(blockPos, dimensionId, KineticBattery.CLOCKWISE if value < 0 else KineticBattery.COUNTER_CLOCKWISE)


def registerValueBoxes(ext):
    if not ext.hasCapability("value_box_scroll"):
        return
    boxes = ext.valueBoxes
    direction = boxes.box(
        "rotation_direction", boxes.SCROLL, offset=_offset, sideActive=_sideActive,
        bounds=(KineticBattery.CLOCKWISE, KineticBattery.COUNTER_CLOCKWISE), title=KineticBattery.DIRECTION_TITLE,
        text=SpeedClutches.directionText, readout=SpeedClutches.directionReadout, hit=boxes.HIT_SLOT,
        value=lambda view: view.value(KineticBattery.COMPONENT, "direction", KineticBattery.DEFAULT_DIRECTION),
        default=KineticBattery.DEFAULT_DIRECTION, onSet=_onSetDirection)
    boxes.register([KineticBattery.KINETIC_BATTERY], [direction])
