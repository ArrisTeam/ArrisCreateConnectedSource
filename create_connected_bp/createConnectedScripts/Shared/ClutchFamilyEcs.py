# -*- coding: utf-8 -*-

from ..CreateSDK.DiodeInterval import formatWorld
from ..CreateSDK.Ecs import Behaviour, Component, Field
from ..CreateSDK.Wrench import IWrenchable, WrenchResult
from . import OverstressClutch
from .Brake import BRAKE, brakeComponents


class CreateConnectedBrakeComponent(Component):
    powered = Field(default=False, persistent=True)


class CreateConnectedOverstressClutchComponent(Component):
    maxDelay = Field(default=OverstressClutch.MIN_DELAY, persistent=True, synced=True)
    delay = Field(default=0, persistent=True)
    clutchState = Field(default=OverstressClutch.COUPLED, persistent=True)
    powered = Field(default=False, persistent=True)


class CreateConnectedOverstressClutchWrench(Behaviour, IWrenchable):

    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        from ..Server.ClutchFamily import resetClutch
        resetClutch(self._entity)
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.PASS_THROUGH


def registerBlocks(ext):
    from ..CreateSDK.Config import CreateBlockBehaviours, CreateBlockInitComponent

    ext.registerComponent(CreateConnectedBrakeComponent)
    ext.registerComponent(CreateConnectedOverstressClutchComponent)
    clutch = list(CreateBlockInitComponent["create:clutch"])
    ext.registerBlock(BRAKE, components=brakeComponents(clutch) + [(CreateConnectedBrakeComponent,)],
                      behaviours=list(CreateBlockBehaviours.get("create:clutch", ())))
    ext.registerBlock(OverstressClutch.OVERSTRESS_CLUTCH,
                      components=clutch + [(CreateConnectedOverstressClutchComponent,)],
                      behaviours=[(CreateConnectedOverstressClutchWrench,)])
    ext.extendClutchBlocks(OverstressClutch.OVERSTRESS_CLUTCH)


def _onSetDelay(blockPos, dimensionId, value, playerId):
    from ..Server.ClutchFamily import setMaxDelay
    return setMaxDelay(blockPos, dimensionId, value)


def _sideActive(view, side):
    return OverstressClutch.valueBoxOnSide(view.value("ThreeFacingComponent", "facing", -1), side)


def registerValueBoxes(ext):
    if not ext.hasCapability("value_box_scroll"):
        return
    boxes = ext.valueBoxes
    delay = boxes.box(
        "uncouple_delay", boxes.SCROLL, location=(8, 8, 15.5), sideActive=_sideActive,
        bounds=(OverstressClutch.MIN_DELAY, OverstressClutch.MAX_DELAY), title=OverstressClutch.DELAY_TITLE,
        text=formatWorld, readout=formatWorld, hit=boxes.HIT_SLOT,
        value=lambda view: view.value(OverstressClutch.COMPONENT, "maxDelay", OverstressClutch.MIN_DELAY),
        default=OverstressClutch.MIN_DELAY, onSet=_onSetDelay)
    boxes.register([OverstressClutch.OVERSTRESS_CLUTCH], [delay])
