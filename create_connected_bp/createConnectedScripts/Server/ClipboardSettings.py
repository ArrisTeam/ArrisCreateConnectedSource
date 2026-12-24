# -*- coding: utf-8 -*-

from ..CreateSDK.BuildPermission import mayBuild
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.WorldEffects import playValueSettingsFeedbackSound
from ..QuModLibs.Server import serverApi
from ..Shared import ClipboardSettings, KineticBattery, KineticBridge, OverstressClutch, SpeedClutches
from .ClutchFamily import setMaxDelay
from .KineticBattery import setDirection as setBatteryDirection
from .KineticBridge import setSetting as setBridgeSetting
from .SpeedClutches import setSetting as setClutchSetting


def _setThreshold(pos, dimensionId, value):
    return setClutchSetting(pos, dimensionId, "threshold", value)


def _setDirection(pos, dimensionId, value):
    return setClutchSetting(pos, dimensionId, "direction", value)


_FIELDS = {
    SpeedClutches.CENTRIFUGAL: (SpeedClutches.COMPONENT, "threshold", _setThreshold),
    SpeedClutches.FREEWHEEL: (SpeedClutches.COMPONENT, "direction", _setDirection),
    OverstressClutch.OVERSTRESS_CLUTCH: (OverstressClutch.COMPONENT, "maxDelay", setMaxDelay),
    KineticBattery.KINETIC_BATTERY: (KineticBattery.COMPONENT, "direction", setBatteryDirection),
    KineticBridge.BRIDGE: (KineticBridge.COMPONENT, "setting", setBridgeSetting),
}


def _current(ctx):
    if ctx.get("entityId") is not None:
        return None
    entity = ServerWorld().getEntityByPos(tuple(ctx["pos"]), ctx["dimensionId"])
    if entity is None or entity.blockName != ctx["blockName"]:
        return None
    componentName, field = _FIELDS[ctx["blockName"]][:2]
    comp = entity.getComponent(componentName)
    return None if comp is None else getattr(comp, field)


def copySettings(ctx):
    value = _current(ctx)
    return None if value is None else ClipboardSettings.write(ctx["blockName"], value)


def pasteSettings(ctx, values):
    current = _current(ctx)
    if current is None or not mayBuild(serverApi, ctx["playerId"]):
        return False
    accepted, value, audible = ClipboardSettings.read(ctx["blockName"], current, values)
    if not accepted:
        return False
    pos, dimensionId = tuple(ctx["pos"]), ctx["dimensionId"]
    if audible:
        playValueSettingsFeedbackSound(pos, dimensionId=dimensionId)
    if value != current:
        _FIELDS[ctx["blockName"]][2](pos, dimensionId, value)
    return True


def registerClipboardSettings(ctx):
    for blockName, key in sorted(ClipboardSettings.KEYS.items()):
        result = ctx.ext.clipboard.registerSettings(blockName, (key,), copySettings, pasteSettings)
        if not (result or {}).get("ok"):
            diagnostic("clipboard settings not registered: %s %s" % (blockName, (result or {}).get("error")))
