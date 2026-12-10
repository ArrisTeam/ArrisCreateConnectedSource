# -*- coding: utf-8 -*-

from ..CreateSDK.ClientBoilers import BoilerGaugeRenderSystem
from ..CreateSDK.ClientFluidUse import GogglesOverlaySystem, _isSneaking, registerItemUseOnInterceptor
from ..CreateSDK.ClientFluids import generationChanged, registerRenderer
from ..CreateSDK.ClientWorldAccess import ClientWorld
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.FluidContainers import FluidContainerRegistry
from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Client import clientApi, levelId
from ..QuModLibs.Systems.Loader.Client import LoaderSystem
from ..Shared import FluidVessel
from ..Shared.FluidVesselEcs import registerBlocks

compFactory = clientApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 523
GAUGE_SYSTEM = "CreateConnectedVesselBoilerGauges"
CREATIVE_GAME_TYPE = 1
EMPTY = "空"
LIQUID_ENTITY = "create_connected:vessel_fluid"
SIZE_QUERIES = ("query.mod.cc_vessel_x", "query.mod.cc_vessel_y", "query.mod.cc_vessel_z")
VISIBLE_QUERY = "query.mod.tank_scale_y"
WATCHED = frozenset([FluidVessel.COMPONENT])

_ext = [None]
_liquids = {}
_pending = set()


def layout(comp, blockPos):
    if comp.width < 1 or not comp.window or comp.fluidAmount <= 0 or comp.axis not in FluidVessel.AXES:
        return None
    controller = (comp.ctrlX, comp.ctrlY, comp.ctrlZ)
    if blockPos is None or controller != tuple(blockPos):
        return None
    level = min(comp.fluidAmount / float(comp.getCapacity()), 1.0)
    return FluidVessel.liquidPlacement(comp.axis, controller, comp.width, comp.height, level)


def _destroy(entityId):
    liquid = _liquids.pop(entityId, None)
    if liquid:
        LoaderSystem.getSystem().DestroyClientEntity(liquid[0])


def _refresh(entity):
    comp = entity.getComponent(FluidVessel.COMPONENT)
    placed = layout(comp, entity.blockPos) if comp is not None else None
    if placed is None:
        _destroy(entity.id)
        return True
    base, size = placed
    liquid = _liquids.get(entity.id)
    if liquid and liquid[1] != base:
        _destroy(entity.id)
        liquid = None
    if not liquid:
        liquidId = LoaderSystem.getSystem().CreateClientEntityByTypeStr(LIQUID_ENTITY, base, (0, 0))
        if not liquidId:
            return False
        compFactory.CreateModel(liquidId).SetEntityShadowShow(False)
        liquid = _liquids[entity.id] = (liquidId, base)
    query = compFactory.CreateQueryVariable(liquid[0])
    if not query:
        return False
    for name, value in zip(SIZE_QUERIES, size):
        query.Set(name, value)
    query.Set(VISIBLE_QUERY, size[1])
    result = _ext[0].fluids.styleFluidColumn(liquid[0], comp.fluidName, comp.fluidAux) or {}
    return result.get("ok") or result.get("error") != "entity_not_ready"


def _registerDisplay():
    @registerSystem("ClientWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedFluidVesselLiquidSystem(System):
        requiredComponents = [FluidVessel.COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateConnectedFluidVesselLiquidSystem, self).onEntityAdded(entity)
            _pending.add(entity.id)

        def onEntityRemoved(self, entity):
            super(CreateConnectedFluidVesselLiquidSystem, self).onEntityRemoved(entity)
            _pending.discard(entity.id)
            _destroy(entity.id)

        def onDimensionChanged(self, toDimensionId):
            for entityId in list(_liquids):
                _destroy(entityId)

        def update(self, dt=0):
            world = self._world
            if generationChanged("CreateConnectedFluidVesselLiquidSystem"):
                _pending.update(_liquids)
            due = set(_pending)
            _pending.clear()
            due.update(entityId for entityId in world._reactivatedEntityIds if entityId in self._matchedEntityIds)
            for entityId in world._syncDirtyEntityIds:
                entity = world.getEntity(entityId) if entityId in self._matchedEntityIds else None
                if entity is not None and entity.isSyncDirty(WATCHED):
                    due.add(entityId)
            for entityId in due:
                entity = world.getEntity(entityId)
                if entity is not None and entity.active and not _refresh(entity):
                    _pending.add(entityId)


def _intercept(args):
    blockName = args.get("blockName", "")
    if blockName not in FluidVessel.BLOCKS or _isSneaking():
        return False
    playerId = clientApi.GetLocalPlayerId()
    if blockName == FluidVessel.VESSEL and compFactory.CreateGame(levelId).GetPlayerGameType(playerId) != CREATIVE_GAME_TYPE:
        return False
    item = compFactory.CreateItem(playerId).GetCarriedItem() or {}
    name = item.get("newItemName", "") if item.get("count", 0) > 0 else ""
    return bool(name) and (FluidContainerRegistry.isFluidContainer(name) or FluidContainerRegistry.isItemTank(name))


def _goggles(ctx):
    entity = ctx["entity"]
    if not ctx["wearingGoggles"] or entity is None:
        return None
    comp = entity.getComponent(FluidVessel.COMPONENT)
    if comp is not None and not comp.isSelfController():
        controller = ClientWorld().getEntityByPos((comp.ctrlX, comp.ctrlY, comp.ctrlZ), ctx["dimensionId"])
        comp = controller.getComponent(FluidVessel.COMPONENT) if controller else None
    if comp is None or comp.isBoiler():
        return None
    name, amount = EMPTY, 0
    if comp.fluidName and comp.fluidAmount > 0:
        name = GogglesOverlaySystem._getFluidDisplayName(compFactory.CreateItem(levelId), comp.fluidName, comp.fluidAux)
        amount = comp.fluidAmount
    return {"fluidContainer": [{"name": name, "current": amount, "max": comp.getCapacity()}]}


def _registerGauges():
    @registerSystem("ClientWorld", priority=2)
    class CreateConnectedVesselBoilerGauges(BoilerGaugeRenderSystem):

        COMPONENT = FluidVessel.COMPONENT
        requiredComponents = [COMPONENT]
        _WATCHED_SYNC_COMPS = frozenset([COMPONENT])


def registerFluidVesselClient(ctx):
    registerBlocks(ctx.ext, gaugeSystem=GAUGE_SYSTEM)
    _registerGauges()
    registerItemUseOnInterceptor(_intercept)
    if ctx.hasCapability("goggle_info_providers"):
        ctx.ext.goggles.registerProvider(FluidVessel.VESSEL, _goggles)
    else:
        diagnostic("fluid vessel goggles not shown: host lacks goggle_info_providers")
    if not ctx.hasCapability("fluid_column_style"):
        diagnostic("fluid vessel liquid not shown: host lacks fluid_column_style")
        return
    _ext[0] = ctx.ext
    query = compFactory.CreateQueryVariable(levelId)
    for name in SIZE_QUERIES:
        query.Register(name, 0.0)
    registerRenderer(LIQUID_ENTITY)
    _registerDisplay()
