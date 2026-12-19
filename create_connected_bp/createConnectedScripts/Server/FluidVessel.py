# -*- coding: utf-8 -*-

from ..CreateSDK.DirectedPlacement import _playWrenchRotateSound
from ..CreateSDK.Ecs import Behaviour, System, registerSystem
from ..CreateSDK.FluidContainers import FluidContainerRegistry
from ..CreateSDK.FluidTankUse import _playExchangeSound, _replaceOrGiveItem, checkCooldown, emptied, filled, handItem, isCreative
from ..CreateSDK.FluidTanks import FluidHandlerBehaviour
from ..CreateSDK.KineticPlacement import isPlayerSneaking
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.RemovalGuards import isGuardedRemoval, isSourceSnapshotLocked
from ..CreateSDK.ServerInteractions import onBlock
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..CreateSDK.ServerBoilers import applyBoilerAttachments, countBoilerAttachmentsAt, fillBoiler, tickBoiler
from ..CreateSDK.ServerRedstone import getBlockStates, horizontalPlacementFacing
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Connectivity, FluidVessel
from ..Shared.FluidVesselEcs import registerBlocks
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 536
BOILER_DISPLAY_SOURCE = "create:boiler"
CREATIVE_GAME_TYPE = 1
DEDUCT_DELAY = 0.1
_unchecked = set()
_pending = set()
_reevaluate = set()
_boilers = set()


def _entity(pos, dimensionId):
    return ServerWorld().getEntityByPos(tuple(pos), dimensionId)


def _vessel(entity, blockName=None):
    if entity is None or (blockName and getattr(entity, "blockName", "") != blockName):
        return None
    return entity.getComponent(FluidVessel.COMPONENT)


def _available(pos, dimensionId):
    return (compFactory.CreateChunkSource(levelId).CheckChunkState(dimensionId, tuple(pos))
            and not ServerWorld().isParkedBlock(tuple(pos), dimensionId))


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
        return _vessel(_entity(pos, self.dimensionId), self.blockName)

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
        if key is None or amount <= 0:
            comp.clearContainedFluid()
            return
        comp.fluidName, comp.fluidAux, comp.fluidNbt = key
        comp.fluidAmount = amount

    def creative(self, pos):
        return self.blockName == FluidVessel.CREATIVE_VESSEL


def _structure(world):
    return Connectivity.Structure(world, FluidVessel.MAX_WIDTH, FluidVessel.maxLength, FluidVessel.PER_BLOCK)


def _sameStructure(world, pos, other):
    a, b = world.part(pos), world.part(other)
    if a is None or b is None:
        return False
    return (a.controller or tuple(pos)) == (b.controller or tuple(other))


def _refreshStates(world, cells):
    stateComp = compFactory.CreateBlockState(levelId)
    around = set()
    for cell in cells:
        around.add(tuple(cell))
        around.update(FluidVessel.offset(cell, name) for name in FluidVessel.DIRECTIONS)
    for cell in around:
        part = world.part(cell)
        controller = world.comp(part.controller or cell) if part else None
        if controller is None:
            continue
        states = dict(stateComp.GetBlockStates(cell, world.dimensionId) or {})
        if not states:
            continue
        wanted = dict(states)
        for name in FluidVessel.DIRECTIONS:
            wanted[FluidVessel.CONNECT_STATES[name]] = _sameStructure(world, cell, FluidVessel.offset(cell, name))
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


def _form(pos, dimensionId):
    pos = tuple(pos)
    entity = _entity(pos, dimensionId)
    comp = _vessel(entity)
    if comp is None or comp.axis not in FluidVessel.AXES or isSourceSnapshotLocked(pos, dimensionId):
        return
    world = _World(dimensionId, entity.blockName)
    _structure(world).formMulti(pos)
    if comp.width < 1:
        world.setPart(pos, Connectivity.Part(None, 1, 1, comp.axis))
    world.changed(pos)
    _refill(world)
    _refreshStates(world, world.touched)
    _reevaluate.add((dimensionId, pos))


def _validate(entity, comp, axis):
    if comp.width < 1 or comp.axis != axis:
        return False
    if comp.isSelfController():
        return True
    controllerPos = (comp.ctrlX, comp.ctrlY, comp.ctrlZ)
    if not _available(controllerPos, entity.dimensionId):
        return True
    block = compFactory.CreateBlockInfo(levelId).GetBlockNew(controllerPos, entity.dimensionId) or {}
    if block.get("name") != entity.blockName:
        return False
    controller = _vessel(_entity(controllerPos, entity.dimensionId), entity.blockName)
    if controller is None:
        return True
    return controller.isSelfController() and (controller.width, controller.height, controller.axis) == (
        comp.width, comp.height, comp.axis)


def _check(pos, dimensionId):
    entity = _entity(pos, dimensionId)
    comp = _vessel(entity)
    if comp is None or isSourceSnapshotLocked(pos, dimensionId):
        return
    axis = (getBlockStates(pos, dimensionId) or {}).get(FluidVessel.AXIS_STATE)
    if _validate(entity, comp, axis):
        _reevaluate.add((dimensionId, pos))
        return
    comp.axis = axis if axis in FluidVessel.AXES else FluidVessel.AXES[0]
    comp.ctrlX, comp.ctrlY, comp.ctrlZ = pos
    comp.width, comp.height = 0, 1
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
    world = _World(dimensionId, entity.blockName, (pos, comp))
    loose = _structure(world).split(pos, removed=True)
    world.removed = (pos, None)
    for cell in loose:
        _pending.add((dimensionId, cell))
    _refreshStates(world, world.touched)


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
            super(CreateConnectedFluidVesselSystem, self).onEntityRemoved(entity)

        def update(self, dt=0):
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
        if clickedName in FluidVessel.BLOCKS:
            clickedAxis = (getBlockStates(clicked, dimensionId) or {}).get(FluidVessel.AXIS_STATE)
    sneaking = isPlayerSneaking(args)
    axis = FluidVessel.placementAxis(clickedAxis, sneaking, horizontalPlacementFacing(args))
    aux = getAuxFromBlockStates(blockName, _placementStates(axis))
    if aux is None:
        return
    args["auxData"] = aux
    if not sneaking and clickedName == blockName:
        _tryMultiPlace(args, blockName, aux, clicked, clickedFace, placed)


def _layerToPlace(blockName, clicked, clickedFace, placed, dimensionId, face):
    part = _World(dimensionId, blockName).part(clicked)
    if part is None:
        return None
    layer = FluidVessel.layerPlacement(part.axis, part.controller or clicked, part.width, part.height, clickedFace, placed)
    if not layer:
        return None
    blockInfo = compFactory.CreateBlockInfo(levelId)
    out = []
    for pos in layer:
        if pos == placed or (blockInfo.GetBlockNew(pos, dimensionId) or {}).get("name") in FluidVessel.BLOCKS:
            continue
        if not blockInfo.MayPlace(blockName, pos, face, dimensionId):
            return None
        out.append(pos)
    return out


def _tryMultiPlace(args, blockName, aux, clicked, clickedFace, placed):
    playerId = args.get("entityId", "")
    if not playerId or compFactory.CreatePlayer(playerId) is None:
        return
    dimensionId = args.get("dimensionId", 0)
    toPlace = _layerToPlace(blockName, clicked, clickedFace, placed, dimensionId, args.get("face", -1))
    if not toPlace:
        return
    creative = compFactory.CreateGame(levelId).GetPlayerGameType(playerId) == CREATIVE_GAME_TYPE
    itemComp = compFactory.CreateItem(playerId)
    slot = itemComp.GetSelectSlotId()
    if not creative and (itemComp.GetPlayerItem(0, slot, True) or {}).get("count", 0) < len(toPlace) + 1:
        return
    blockInfo = compFactory.CreateBlockInfo(levelId)
    placedCount = 0
    for pos in toPlace:
        if blockInfo.SetBlockNew(pos, {"name": blockName, "aux": aux}, 0, dimensionId):
            placedCount += 1
    if creative or placedCount <= 0:
        return

    def deduct():
        hand = compFactory.CreateItem(playerId).GetPlayerItem(0, slot, True) or {}
        if hand.get("newItemName") == blockName:
            compFactory.CreateItem(playerId).SetInvItemNum(slot, max(hand.get("count", 0) - placedCount, 0))

    compFactory.CreateGame(levelId).AddTimer(DEDUCT_DELAY, deduct)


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
    if isSourceSnapshotLocked(ctx.blockPos, ctx.dimensionId) or not checkCooldown(ctx.playerId, ctx.blockPos):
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


def registerFluidVessel(ctx):
    registerBlocks(ctx.ext, onAttachmentsChanged=_onAttachmentsChanged)
    _registerSystem()
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    if ctx.hasCapability("display_sources"):
        result = ctx.ext.display.attachSource(FluidVessel.VESSEL, BOILER_DISPLAY_SOURCE)
        if not (result or {}).get("ok"):
            diagnostic("fluid vessel boiler display source not attached: %s" % (result or {}).get("error"))
    onBlock(FluidVessel.VESSEL, sneakBypass=True)(_useVessel)
    onBlock(FluidVessel.CREATIVE_VESSEL, sneakBypass=True)(_useCreativeVessel)
