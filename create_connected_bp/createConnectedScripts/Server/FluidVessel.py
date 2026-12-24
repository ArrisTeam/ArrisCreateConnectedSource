# -*- coding: utf-8 -*-

from ..ArrisKit.Server.LayerPlacement import placeLayerSoon
from ..CreateSDK.ContraptionStorage import registerMountedFluidBlock, registerMultiBlockContainer, registerSnapshotRestore
from ..CreateSDK.DirectedPlacement import _playWrenchRotateSound
from ..CreateSDK.Ecs import Behaviour, System, registerSystem
from ..CreateSDK.FluidContainers import FluidContainerRegistry
from ..CreateSDK.FluidTankUse import _playExchangeSound, _replaceOrGiveItem, emptied, filled, handItem, isCreative
from ..CreateSDK.FluidTanks import FluidHandlerBehaviour
from ..CreateSDK.KineticPlacement import isPlayerSneaking
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.RemovalGuards import isGuardedRemoval, isSourceSnapshotLocked
from ..CreateSDK.ServerInteractions import onBlock
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..CreateSDK.ServerBoilers import (applyBoilerAttachments, boilerTickStates, countBoilerAttachmentsAt, fillBoiler,
                                       tickBoiler)
from ..CreateSDK.ServerRedstone import getBlockStates, horizontalPlacementFacing
from ..CreateSDK.Unobstructed import isUnobstructed
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Connectivity, FluidVessel
from ..Shared.FluidVesselEcs import registerBlocks
from .EventListen import listenServerEvent
from .PressClaim import claimPress
from .StructureCells import claimant, entityAt, isIntact

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 536
BOILER_DISPLAY_SOURCE = "create:boiler"
BUCKET = 1000
BUCKET_UNIT = "桶"
BOILER_TANK_BUCKETS = 10
LANDING_TICKS = 20
_unchecked = set()
_pending = set()
_reevaluate = set()
_boilers = set()
_landing = {}
_mountedAxis = [False]


def _entity(pos, dimensionId):
    return ServerWorld().getEntityByPos(tuple(pos), dimensionId)


def _vessel(entity, blockName=None):
    if entity is None or (blockName and getattr(entity, "blockName", "") != blockName):
        return None
    return entity.getComponent(FluidVessel.COMPONENT)


class _World(object):

    def __init__(self, dimensionId, blockName, removed=None):
        self.dimensionId = dimensionId
        self.blockName = blockName
        self.removed = removed
        self.touched = set()

    def comp(self, pos):
        pos = tuple(pos)
        if self.removed is not None and pos == self.removed[0]:
            return self.removed[1]
        return _vessel(entityAt(pos, self.dimensionId, (self.blockName,)), self.blockName)

    def part(self, pos):
        comp = self.comp(pos)
        if comp is None or comp.axis not in FluidVessel.AXES:
            return None
        if comp.width < 1:
            return Connectivity.Part(None, 1, 1, comp.axis)
        controller = None if comp.isSelfController() else (comp.ctrlX, comp.ctrlY, comp.ctrlZ)
        return Connectivity.Part(controller, comp.width, max(1, comp.height), comp.axis)

    def setPart(self, pos, part):
        comp = self.comp(pos)
        if comp is None:
            return
        comp.ctrlX, comp.ctrlY, comp.ctrlZ = tuple(pos) if part.controller is None else part.controller
        comp.width, comp.height = part.width, part.height

    def changed(self, pos):
        self.touched.add(tuple(pos))

    def fluid(self, pos):
        comp = self.comp(pos)
        if comp is None or not comp.fluidName:
            return None
        return (comp.fluidName, comp.fluidAux, comp.fluidNbt), comp.fluidAmount

    def setFluid(self, pos, key, amount):
        comp = self.comp(pos)
        if comp is None:
            return
        comp.fluidName, comp.fluidAux, comp.fluidNbt = key if key is not None and amount > 0 else ("", 0, None)
        comp.fluidAmount = max(0, amount)

    def creative(self, pos):
        return self.blockName == FluidVessel.CREATIVE_VESSEL

    def inherit(self, pos, controllerPos):
        source = self.comp(controllerPos) if controllerPos is not None else None
        self.comp(pos).window = source is not None and bool(source.window)

    def queue(self, cells):
        for cell in cells:
            self.comp(cell).width = 0
            _pending.add((self.dimensionId, cell))


def _structure(world):
    return Connectivity.Structure(world, FluidVessel.MAX_WIDTH, FluidVessel.maxLength, FluidVessel.PER_BLOCK, world.inherit)


def _refreshStates(world, cells):
    stateComp = compFactory.CreateBlockState(levelId)
    for cell in cells:
        part = world.part(cell)
        controller = world.comp(part.controller or cell) if part else None
        if controller is None:
            continue
        states = dict(stateComp.GetBlockStates(cell, world.dimensionId) or {})
        if not states:
            continue
        wanted = dict(states)
        for name in FluidVessel.DIRECTIONS:
            wanted[FluidVessel.CONNECT_STATES[name]] = Connectivity.contains(
                part.controller or cell, part.axis, part.width, part.height, FluidVessel.offset(cell, name))
        wanted[FluidVessel.WIDTH_STATE] = min(FluidVessel.MAX_WIDTH, part.width)
        wanted[FluidVessel.WINDOW_STATE] = bool(controller.window)
        if wanted != states:
            stateComp.SetBlockStates(cell, wanted, world.dimensionId)


def _refill(world):
    if world.blockName != FluidVessel.CREATIVE_VESSEL:
        return
    for cell in world.touched:
        comp = world.comp(cell)
        if comp is not None and comp.fluidName and comp.isSelfController():
            comp.fluidAmount = comp.getCapacity()


def _forgetMeters(world):
    meters = boilerTickStates()
    for cell in world.touched if meters else ():
        entity = _entity(cell, world.dimensionId)
        if entity is not None:
            meters.pop(entity.id, None)


def _form(pos, dimensionId):
    pos = tuple(pos)
    entity = entityAt(pos, dimensionId, FluidVessel.BLOCKS)
    comp = _vessel(entity)
    if comp is None or comp.width >= 1 or comp.axis not in FluidVessel.AXES or isSourceSnapshotLocked(pos, dimensionId):
        return
    world = _World(dimensionId, entity.blockName)
    world.queue(_structure(world).update(pos))
    if comp.width < 1:
        world.setPart(pos, Connectivity.Part(None, 1, 1, comp.axis))
    world.changed(pos)
    _forgetMeters(world)
    _refill(world)
    _refreshStates(world, world.touched)
    _reevaluate.update((dimensionId, cell) for cell in world.touched)


def _split(pos, dimensionId, blockName, comp=None):
    world = _World(dimensionId, blockName, None if comp is None else (pos, comp))
    loose = _structure(world).split(pos, removed=comp is not None)
    if comp is not None:
        world.removed = (pos, None)
    world.queue(loose)
    _forgetMeters(world)
    _refreshStates(world, world.touched)


def _recordAt(pos, dimensionId, blockName):
    comp = _vessel(_entity(pos, dimensionId), blockName)
    return ((comp.ctrlX, comp.ctrlY, comp.ctrlZ), comp.axis, comp.width, comp.height) if comp is not None else None


def _check(pos, dimensionId):
    entity = _entity(pos, dimensionId)
    comp = _vessel(entity)
    if comp is None or isSourceSnapshotLocked(pos, dimensionId):
        return
    states, blockName = getBlockStates(pos, dimensionId) or {}, entity.blockName
    axis = states.get(FluidVessel.AXIS_STATE)
    recordAt = lambda cell: _recordAt(cell, dimensionId, blockName)
    if comp.width < 1:
        cell = claimant(pos, recordAt)
        if cell is not None:
            _split(cell, dimensionId, blockName)
    elif comp.axis == axis:
        if isIntact(pos, dimensionId, blockName, recordAt(pos), recordAt):
            _reevaluate.add((dimensionId, pos))
            return
        if comp.isSelfController():
            _split(pos, dimensionId, blockName)
    comp.axis = axis if axis in FluidVessel.AXES else FluidVessel.AXES[0]
    comp.ctrlX, comp.ctrlY, comp.ctrlZ = pos
    comp.width, comp.height = 0, 1
    comp.window = bool(states.get(FluidVessel.WINDOW_STATE, True))
    _pending.add((dimensionId, pos))


def _controllerOf(entity):
    comp = _vessel(entity)
    if comp is None or isSourceSnapshotLocked(entity.blockPos, entity.dimensionId):
        return None
    if comp.isSelfController():
        return comp
    controllerPos = (comp.ctrlX, comp.ctrlY, comp.ctrlZ)
    if isSourceSnapshotLocked(controllerPos, entity.dimensionId):
        return None
    return _vessel(_entity(controllerPos, entity.dimensionId), entity.blockName)


def _wireFluidHandlers(entity):
    behaviour = Behaviour.getFromEntity(entity, FluidHandlerBehaviour)
    if behaviour is None:
        return

    def insert(fluidName, amount, simulate, aux, nbt=None):
        controller = _controllerOf(entity)
        if controller is None:
            return 0
        if controller.isBoiler():
            return fillBoiler(controller, fluidName, amount, simulate, aux, nbt)
        return controller.insertFluid(fluidName, amount, simulate, aux, nbt)

    def extract(fluidName, amount, simulate, nbt=None):
        controller = _controllerOf(entity)
        if controller is None or controller.isBoiler():
            return 0
        return controller.extractFluid(fluidName, amount, simulate, nbt)

    def contents():
        controller = _controllerOf(entity)
        return controller.getContents() if controller and not controller.isBoiler() else []

    behaviour.setInsertHandler(insert)
    behaviour.setExtractHandler(extract)
    behaviour.setContentsHandler(contents)


def toggleWindows(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    if isSourceSnapshotLocked(pos, dimensionId):
        return
    world = _World(dimensionId, entity.blockName)
    part = world.part(pos)
    origin = (part.controller or pos) if part else None
    controller = world.comp(origin) if origin else None
    if controller is None or controller.isBoiler():
        return
    controller.window = not controller.window
    _refreshStates(world, Connectivity.cellsOf(origin, part.axis, part.width, part.height))
    _playWrenchRotateSound(pos, dimensionId=dimensionId)


def _cellsWithAttachments(cells, dimensionId):
    blockInfo, inside, out = compFactory.CreateBlockInfo(levelId), set(cells), []
    for cell in cells:
        for name in FluidVessel.DIRECTIONS:
            neighbor = FluidVessel.offset(cell, name)
            if neighbor not in inside and (blockInfo.GetBlockNew(neighbor, dimensionId) or {}).get("name") \
                    in FluidVessel.BOILER_ATTACHMENTS:
                out.append(cell)
                break
    return out


def evaluateBoiler(pos, dimensionId, seen=None):
    entity = _entity(pos, dimensionId)
    controller = _controllerOf(entity) if entity is not None else None
    if controller is None or controller.width < 1 or controller._entity is None:
        return
    controllerPos = tuple(controller._entity.blockPos)
    if seen is not None:
        if (dimensionId, controllerPos) in seen:
            return
        seen.add((dimensionId, controllerPos))
    wasBoiler = controller.isBoiler()
    cells = _cellsWithAttachments(controller.boilerCells(controllerPos), dimensionId)
    engines, whistles, whistlePositions = countBoilerAttachmentsAt(cells, dimensionId)
    boiler = applyBoilerAttachments(controller, controllerPos, dimensionId, engines, whistles, whistlePositions)
    key = (dimensionId, controllerPos)
    if boiler:
        _boilers.add(key)
    else:
        _boilers.discard(key)
        boilerTickStates().pop(controller._entity.id, None)
    if boiler and not wasBoiler and controller.window:
        controller.window = False
        world = _World(dimensionId, controller._entity.blockName)
        _refreshStates(world, Connectivity.cellsOf(controllerPos, controller.axis, controller.width, controller.height))


def _onAttachmentsChanged(pos, dimensionId):
    _reevaluate.add((dimensionId, tuple(pos)))


def _onNeighborChanged(args):
    if args.get("blockName") not in FluidVessel.BLOCKS \
            or not FluidVessel.mayChangeAttachments(args.get("fromBlockName"), args.get("toBlockName")):
        return
    _reevaluate.add((args["dimensionId"], (args["posX"], args["posY"], args["posZ"])))


def _tickBoilers():
    for key in list(_boilers):
        dimensionId, pos = key
        entity = _entity(pos, dimensionId)
        comp = _vessel(entity)
        if comp is None or not comp.isSelfController() or not comp.isBoiler():
            _boilers.discard(key)
            continue
        if not isSourceSnapshotLocked(pos, dimensionId):
            tickBoiler(entity, comp)


def _onCellRemoved(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    _unchecked.discard((dimensionId, pos))
    _pending.discard((dimensionId, pos))
    comp = _vessel(entity)
    if comp is None or comp.width < 1 or isGuardedRemoval(pos, dimensionId) or isSourceSnapshotLocked(pos, dimensionId):
        return
    _split(pos, dimensionId, entity.blockName, comp)


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedFluidVesselSystem(System):
        requiredComponents = [FluidVessel.COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateConnectedFluidVesselSystem, self).onEntityAdded(entity)
            _wireFluidHandlers(entity)
            _unchecked.add((entity.dimensionId, tuple(entity.blockPos)))

        def onEntityRemoved(self, entity):
            _onCellRemoved(entity)
            boilerTickStates().pop(entity.id, None)
            super(CreateConnectedFluidVesselSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            if _vessel(entity) is not None:
                boilerTickStates().pop(entity.id, None)
            super(CreateConnectedFluidVesselSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            if _landing:
                _expireLandings()
            if _unchecked:
                for dimensionId, pos in sorted(_unchecked):
                    _unchecked.discard((dimensionId, pos))
                    _check(pos, dimensionId)
            if _pending:
                for dimensionId, pos in sorted(_pending):
                    _pending.discard((dimensionId, pos))
                    _form(pos, dimensionId)
            if _reevaluate:
                seen = set()
                for dimensionId, pos in sorted(_reevaluate):
                    _reevaluate.discard((dimensionId, pos))
                    evaluateBoiler(pos, dimensionId, seen)
            if _boilers:
                _tickBoilers()


def _placementStates(axis):
    states = {FluidVessel.AXIS_STATE: axis, FluidVessel.WINDOW_STATE: True, FluidVessel.WIDTH_STATE: 1}
    states.update((FluidVessel.CONNECT_STATES[name], False) for name in FluidVessel.DIRECTIONS)
    return states


def _horizontalAxis(pos, dimensionId, blockName):
    state = FluidVessel.HORIZONTAL_AXIS_STATES.get(blockName)
    return (getBlockStates(pos, dimensionId) or {}).get(state) if state else None


def _onPlace(args, blockName):
    face = args.get("face", -1)
    clickedFace = FluidVessel.FACES[face] if face in range(len(FluidVessel.FACES)) else None
    placed = (args["x"], args["y"], args["z"])
    dimensionId = args.get("dimensionId", 0)
    clicked, clickedName, clickedAxis = None, None, None
    if clickedFace is not None:
        delta = FluidVessel.OFFSETS[clickedFace]
        clicked = (placed[0] - delta[0], placed[1] - delta[1], placed[2] - delta[2])
        clickedName = (compFactory.CreateBlockInfo(levelId).GetBlockNew(clicked, dimensionId) or {}).get("name")
        clickedAxis = _horizontalAxis(clicked, dimensionId, clickedName)
    sneaking = isPlayerSneaking(args)
    axis = FluidVessel.placementAxis(clickedAxis, sneaking, horizontalPlacementFacing(args))
    aux = getAuxFromBlockStates(blockName, _placementStates(axis))
    if aux is None:
        return
    args["auxData"] = aux
    if not sneaking and clickedName == blockName:
        _tryMultiPlace(args, blockName, aux, clicked, clickedFace, placed)


def _tryMultiPlace(args, blockName, aux, clicked, clickedFace, placed):
    playerId = args.get("entityId", "")
    if not playerId or compFactory.CreatePlayer(playerId) is None:
        return
    dimensionId = args.get("dimensionId", 0)
    part = _World(dimensionId, blockName).part(clicked)
    if part is None:
        return
    layer = FluidVessel.layerPlacement(part.axis, part.controller or clicked, part.width, part.height, clickedFace, placed)
    if layer:
        placeLayerSoon(playerId, dimensionId, blockName, aux, layer, placed, args.get("face", -1), FluidVessel.BLOCKS,
                       unobstructed=isUnobstructed or None)


def _onDeployed(ctx):
    facing = FluidVessel.FACES[ctx.face ^ 1]
    pos = tuple(ctx.pos)
    behind = FluidVessel.offset(pos, facing)
    name = (compFactory.CreateBlockInfo(levelId).GetBlockNew(behind, ctx.dimensionId) or {}).get("name")
    axis = FluidVessel.placementAxis(_horizontalAxis(behind, ctx.dimensionId, name), False, facing)
    states = dict(getBlockStates(pos, ctx.dimensionId) or {})
    if states and states.get(FluidVessel.AXIS_STATE) != axis:
        states[FluidVessel.AXIS_STATE] = axis
        compFactory.CreateBlockState(levelId).SetBlockStates(pos, states, ctx.dimensionId)


class CreateConnectedFluidVesselPlacement(PlacementRules):
    BLOCK_ID = FluidVessel.VESSEL

    def onPlace(self, args):
        _onPlace(args, self.BLOCK_ID)


class CreateConnectedCreativeFluidVesselPlacement(PlacementRules):
    BLOCK_ID = FluidVessel.CREATIVE_VESSEL

    def onPlace(self, args):
        _onPlace(args, self.BLOCK_ID)


def _exchangesFluid(itemName):
    return FluidContainerRegistry.isFluidContainer(itemName) or FluidContainerRegistry.isItemTank(itemName)


def _emptyInto(controller, held, creativeBlock):
    name = held.get("newItemName", "")
    if FluidContainerRegistry.isItemTank(name):
        out = emptied(held)
        pours = [out] if out is not None else []
    else:
        pours = []
        for rule in FluidContainerRegistry.findEmptyingRules(name) or ():
            aux = rule.matchAux(held)
            if aux is not None:
                pours.append((rule.fluid, aux, rule.amount, rule.emptiedItem()))
    for fluid, aux, amount, container in pours:
        if controller.isBoiler():
            if fillBoiler(controller, fluid, amount, True, aux) < amount:
                continue
            fillBoiler(controller, fluid, amount, False, aux)
            return fluid, container
        if controller.insertFluid(fluid, amount, True, aux) < amount:
            continue
        if creativeBlock:
            controller.setContainedFluid(fluid, aux)
        else:
            controller.insertFluid(fluid, amount, False, aux)
        return fluid, container
    return None


def _fillFrom(controller, held, creativeBlock):
    fluid, aux = controller.fluidName, controller.fluidAux
    if not fluid or controller.fluidAmount <= 0:
        return None
    name = held.get("newItemName", "")
    result = None
    if FluidContainerRegistry.isItemTank(name):
        result = filled(held, fluid, aux, controller.fluidAmount)
    elif FluidContainerRegistry.isEmptyContainer(name):
        for rule in FluidContainerRegistry.findAllFillingRules(name):
            if rule.fluid == fluid and rule.amount > 0:
                item = {"newItemName": rule.result, "count": 1, "newAuxValue": 0}
                result = (rule.amount, rule.auxApplier(item, aux) if rule.auxApplier else item)
                break
    if result is None or controller.extractFluid(fluid, result[0], True) < result[0]:
        return None
    if creativeBlock:
        controller.clearContainedFluid()
    else:
        controller.extractFluid(fluid, result[0], False)
    return fluid, result[1]


def _onUse(ctx, creativeBlock):
    if ctx.sneaking or ctx.isEmpty or not _exchangesFluid(ctx.handItemName):
        return None
    if not creativeBlock and not isCreative(ctx.playerId):
        return None
    if isSourceSnapshotLocked(ctx.blockPos, ctx.dimensionId) or not claimPress(ctx, "fluid_vessel"):
        return True
    entity = _entity(ctx.blockPos, ctx.dimensionId)
    controller = _controllerOf(entity) if entity is not None else None
    held = handItem(ctx.playerId, ctx.selectSlot)
    if controller is None or not held:
        return True
    done = _emptyInto(controller, held, creativeBlock)
    emptying = done is not None
    if not emptying and not controller.isBoiler():
        done = _fillFrom(controller, held, creativeBlock)
    if done is None:
        return True
    fluid, item = done
    if not isCreative(ctx.playerId):
        _replaceOrGiveItem(ctx.playerId, ctx.selectSlot, held.get("count", 1), held.get("newItemName", ""), item)
    _playExchangeSound(ctx.blockPos, fluid, controller.fluidAmount, emptying, dimensionId=ctx.dimensionId)
    return True


def _useVessel(ctx):
    return _onUse(ctx, False)


def _useCreativeVessel(ctx):
    return _onUse(ctx, True)


def captureMounted(pos, dimensionId):
    comp = _vessel(_entity(pos, dimensionId))
    if comp is None or not comp.isSelfController() or comp.fluidNbt:
        return None
    snapshot = {"fluidName": comp.fluidName or "", "fluidAmount": int(comp.fluidAmount), "fluidAux": int(comp.fluidAux),
                "capacity": int(comp.getCapacity()), "window": False}
    if _mountedAxis[0] and comp.axis in FluidVessel.AXES:
        snapshot.update(window=bool(comp.window), axis=comp.axis, width=max(1, int(comp.width)), height=max(1, int(comp.height)))
    return snapshot


def _pour(comp, snapshot):
    amount = int(snapshot.get("fluidAmount", 0) or 0)
    name = str(snapshot.get("fluidName") or "") if amount > 0 else ""
    comp.fluidName, comp.fluidAmount = name, amount if name else 0
    comp.fluidAux, comp.fluidNbt = int(snapshot.get("fluidAux", 0) or 0) if name else 0, None


def restoreMounted(pos, dimensionId, snapshot):
    pos = tuple(int(value) for value in pos)
    comp = _vessel(_entity(pos, dimensionId))
    if comp is None:
        _landing[(dimensionId, pos)] = [dict(snapshot), LANDING_TICKS]
    else:
        _pour(comp, snapshot)
    return True


def _expireLandings():
    for key, entry in list(_landing.items()):
        entry[1] -= 1
        if entry[1] > 0:
            continue
        del _landing[key]
        dimensionId, pos = key
        entity = _entity(pos, dimensionId)
        comp = _vessel(entity)
        if comp is None:
            diagnostic("fluid vessel at %r did not come back from the contraption, lost %r" % (key, entry[0]))
            continue
        _split(pos, dimensionId, entity.blockName)
        _pour(comp, entry[0])
        comp.width = 0
        _pending.add(key)


def _onRestored(entity, comp, _snapshot):
    key = (entity.dimensionId, tuple(entity.blockPos))
    landed = _landing.pop(key, None)
    if landed is not None:
        _pour(comp, landed[0])
    _unchecked.add(key)


def _thresholdTarget(blockPos, dimensionId):
    entity = _entity(blockPos, dimensionId)
    controller = _controllerOf(entity) if entity is not None else None
    if controller is None:
        return None
    if controller.isBoiler():
        return 0, 0, BOILER_TANK_BUCKETS
    return int(controller.fluidAmount) // BUCKET, 0, int(controller.getCapacity()) // BUCKET


def _register(what, result):
    if not (result or {}).get("ok"):
        diagnostic("fluid vessel %s not registered: %s" % (what, (result or {}).get("error")))


def registerFluidVessel(ctx):
    registerBlocks(ctx.ext, onAttachmentsChanged=_onAttachmentsChanged)
    registerMultiBlockContainer(FluidVessel.BLOCKS, FluidVessel.COMPONENT, "width")
    registerSnapshotRestore(FluidVessel.COMPONENT, _onRestored)
    _mountedAxis[0] = ctx.hasCapability("mounted_fluid_axis")
    registerMountedFluidBlock(FluidVessel.VESSEL, captureMounted, restoreMounted)
    _registerSystem()
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    if ctx.hasCapability("display_sources"):
        _register("boiler display source", ctx.ext.display.attachSource(FluidVessel.VESSEL, BOILER_DISPLAY_SOURCE))
    for blockName in FluidVessel.BLOCKS:
        if ctx.hasCapability("threshold_targets"):
            _register("threshold target", ctx.ext.redstone.registerThresholdTarget(blockName, _thresholdTarget, unit=BUCKET_UNIT))
        if ctx.hasCapability("deployer_placed_block"):
            _register("deployer placement", ctx.ext.deployers.registerPlacedBlock(blockName, _onDeployed))
    onBlock(FluidVessel.VESSEL, sneakBypass=True)(_useVessel)
    onBlock(FluidVessel.CREATIVE_VESSEL, sneakBypass=True)(_useCreativeVessel)
