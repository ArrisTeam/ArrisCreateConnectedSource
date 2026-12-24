# -*- coding: utf-8 -*-

from ..CreateSDK.SchematicSafeFields import SAFE_FIELDS_BY_BLOCK
from ..Shared import FluidVessel, KineticBattery, KineticBridge, OverstressClutch, SpeedClutches

SETTINGS = {
    OverstressClutch.COMPONENT: ("maxDelay",),
    SpeedClutches.COMPONENT: ("threshold", "direction"),
    KineticBattery.COMPONENT: ("direction",),
    KineticBridge.COMPONENT: ("setting",),
    FluidVessel.COMPONENT: ("window",),
}
CREATIVE_FLUID = ("fluidName", "fluidAmount", "fluidAux", "fluidNbt")


def registerSchematicSettings(ctx):
    for componentName, fields in sorted(SETTINGS.items()):
        ctx.ext.schematic.registerSafeFields(componentName, fields)
    SAFE_FIELDS_BY_BLOCK[FluidVessel.CREATIVE_VESSEL] = {FluidVessel.COMPONENT: CREATIVE_FLUID}
