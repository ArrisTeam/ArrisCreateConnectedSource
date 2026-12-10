# -*- coding: utf-8 -*-

from ..CreateSDK.ClientFluidUse import _isSneaking, registerItemUseOnInterceptor
from ..CreateSDK.ClientWorldAccess import ClientWorld
from ..CreateSDK.SplitShafts import client as splitShafts
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import KineticBattery
from ..Shared.KineticBatteryEcs import completeOf, facingOf, registerBlocks, registerValueBoxes
from . import ClutchPose, KineticPhases

compFactory = clientApi.GetEngineCompFactory()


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


def _intercept(args):
    held = _carriedName()
    if held == KineticBattery.CHARGED_BATTERY:
        return True
    if held != KineticBattery.KINETIC_BATTERY or args.get("blockName", "") != KineticBattery.KINETIC_BATTERY:
        return False
    if _isSneaking():
        return False
    dimensionId = compFactory.CreateGame(levelId).GetCurrentDimension()
    entity = ClientWorld().getEntityByPos((args["x"], args["y"], args["z"]), dimensionId)
    comp = entity.getComponent(KineticBattery.COMPONENT) if entity is not None else None
    return comp is not None and KineticBattery.swap(bool(comp.discharging), int(comp.level), 0.0, held, True) is not None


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
