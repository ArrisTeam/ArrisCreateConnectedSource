# -*- coding: utf-8 -*-

from ..CreateSDK.ClientPlacements import ClutchPlacement
from ..CreateSDK.Ecs import System, registerSystem
from ..QuModLibs.Client import clientApi
from ..Shared import Brake, OverstressClutch
from ..Shared.ClutchFamilyEcs import registerBlocks, registerValueBoxes

compFactory = clientApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 510
SETTINGS_SECTION = "create_connected:fx"


class BrakePlacement(ClutchPlacement):
    BLOCK_ID = Brake.BRAKE


class OverstressClutchPlacement(ClutchPlacement):
    BLOCK_ID = OverstressClutch.OVERSTRESS_CLUTCH


def _highlighted(line):
    parts = line.split("_")
    return {"value": "".join(parts), "color": "gray",
            "segments": [{"text": part, "color": "white" if index % 2 else "gray"} for index, part in enumerate(parts) if part]}


def _uncoupledTooltip(ctx):
    entity = ctx.get("entity")
    rpmComp = entity.getComponent("RPMComponent") if entity else None
    if rpmComp is None or not rpmComp.clutchPowered:
        return None
    rows = [{"value": OverstressClutch.UNCOUPLED_LABEL, "color": "gold"}]
    rows += [_highlighted(line) for line in OverstressClutch.UNCOUPLED_EXPLANATION]
    return {"rows": rows, "keepKineticPanels": True}


def _registerBrakeSmoke(ext):
    settings = ext.settings if ext.hasCapability("client_settings") else None
    if settings is not None:
        settings.addSection(SETTINGS_SECTION, "创意传动")
        settings.addToggle(Brake.SMOKE_SETTING, "制动器 · 烟雾", kind="particle", section=SETTINGS_SECTION)
    particles = compFactory.CreateParticleSystem(None)

    @registerSystem("ClientWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedBrakeSmokeSystem(System):

        requiredComponents = [Brake.COMPONENT, "NetworkComponent", "StressConsumerComponent"]

        def __init__(self, world):
            super(CreateConnectedBrakeSmokeSystem, self).__init__(world)
            self._tick = 0

        def update(self, dt=0):
            self._tick += 1
            if self._tick % Brake.SMOKE_INTERVAL:
                return
            for entity in list(self._matchedEntities):
                if not entity.active:
                    continue
                if float(entity.getComponent("StressConsumerComponent").baseStress or 0.0) <= 0.0:
                    continue
                if not entity.getComponent("NetworkComponent").getSpeed():
                    continue
                pos = entity.blockPos
                if settings is not None and not (settings.isEnabled(Brake.SMOKE_SETTING)
                                                 and settings.inRange(pos, entity.dimensionId)):
                    continue
                particles.Create(Brake.SMOKE_PARTICLE, (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5))


def registerClutchFamilyClient(ctx):
    registerBlocks(ctx.ext)
    registerValueBoxes(ctx.ext)
    if ctx.hasCapability("goggle_info_providers"):
        ctx.ext.goggles.registerProvider(OverstressClutch.OVERSTRESS_CLUTCH, _uncoupledTooltip)
    _registerBrakeSmoke(ctx.ext)
