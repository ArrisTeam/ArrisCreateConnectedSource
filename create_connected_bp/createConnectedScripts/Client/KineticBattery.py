# -*- coding: utf-8 -*-

import time

from ..CreateSDK.ClientCopycats import current as currentPress
from ..CreateSDK.ClientFluidUse import _isSneaking, registerItemUseOnInterceptor
from ..CreateSDK.ClientWorldAccess import ClientWorld
from ..CreateSDK.SplitShafts import client as splitShafts
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import KineticBattery
from ..Shared.KineticBatteryEcs import completeOf, facingOf, registerBlocks, registerValueBoxes
from . import ClutchPose, KineticPhases

compFactory = clientApi.GetEngineCompFactory()

_REPEAT_SECONDS = 0.2
_taken = {"press": None, "cell": None, "at": 0.0}


class KineticBatteryPose(ClutchPose.ClutchPose):
    BLOCK_ID = KineticBattery.KINETIC_BATTERY


def _modifier(entity, face, sourceFace):
    comp = entity.getComponent(KineticBattery.COMPONENT)
    facing = facingOf(entity)
    if comp is None or facing < 0:
        return 1.0
    return KineticBattery.modifier(facing, completeOf(comp), face)


def _carriedName():
    item = compFactory.CreateItem(clientApi.GetLocalPlayerId()).GetCarriedItem() or {}
    return item.get("newItemName", "") if item.get("count", 0) > 0 else ""


def _swaps(cell):
    entity = ClientWorld().getEntityByPos(cell, compFactory.CreateGame(levelId).GetCurrentDimension())
    comp = entity.getComponent(KineticBattery.COMPONENT) if entity is not None else None
    return comp is not None and KineticBattery.swap(
        bool(comp.discharging), int(comp.level), 0.0, KineticBattery.KINETIC_BATTERY, True) is not None


def _press():
    return currentPress() if currentPress else None


def _repeats(cell, now):
    same = _press() == _taken["press"] if currentPress else cell == _taken["cell"]
    return same and 0 <= now - _taken["at"] < _REPEAT_SECONDS


def _intercept(args):
    held, cell, now = _carriedName(), (args["x"], args["y"], args["z"]), time.time()
    if held == KineticBattery.KINETIC_BATTERY:
        if args.get("blockName", "") != KineticBattery.KINETIC_BATTERY or _isSneaking():
            return False
        if _repeats(cell, now):
            return True
        if not _swaps(cell):
            return False
    elif held != KineticBattery.CHARGED_BATTERY:
        return False
    _taken.update(press=_press(), cell=cell, at=now)
    return True


def _goggles(ctx):
    entity = ctx["entity"]
    if not ctx["wearingGoggles"] or entity is None:
        return None
    comp = entity.getComponent(KineticBattery.COMPONENT)
    if comp is None:
        return None
    hours = float(comp.shownCharge)
    status = KineticBattery.statusText(bool(comp.discharging), completeOf(comp), bool(comp.loaded))
    capacity = KineticBattery.formatHours(KineticBattery.CAPACITY_SU_HOURS)
    return {
        "rows": [
            {"label": "电池状态", "value": status, "unit": "", "color": "green"},
            {"label": "能量", "value": KineticBattery.chargeBar(hours * KineticBattery.TICKS_PER_HOUR), "unit": "",
             "color": "gray"},
            {"label": "", "value": "%s / %s" % (KineticBattery.formatHours(hours), capacity),
             "unit": KineticBattery.UNIT, "color": "aqua"},
        ],
        "keepKineticPanels": True,
    }


def registerKineticBatteryClient(ctx):
    registerBlocks(ctx.ext)
    registerValueBoxes(ctx.ext)
    splitShafts.register(KineticBattery.KINETIC_BATTERY, _modifier, channels=ClutchPose.channels,
                         watch=(KineticBattery.COMPONENT,))
    KineticPhases.register(KineticBattery.KINETIC_BATTERY, ClutchPose.phases)
    registerItemUseOnInterceptor(_intercept)
    if ctx.hasCapability("arm_points"):
        ctx.ext.registerArmPoint(KineticBattery.KINETIC_BATTERY, "deposit_only")
    if ctx.hasCapability("goggle_info_providers"):
        ctx.ext.goggles.registerProvider(KineticBattery.KINETIC_BATTERY, _goggles)
