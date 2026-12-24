# -*- coding: utf-8 -*-

from ..ArrisKit.Server.LayerPlacement import placeLayerSoon
from ..CreateSDK.ContraptionStorage import registerMultiBlockContainer, registerSnapshotRestore
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Funnels import FunnelContainerHandler
from ..CreateSDK.Inventory import HopperIOHelper, getMaxStackSize
from ..CreateSDK.KineticPlacement import isPlayerSneaking
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.RemovalGuards import isGuardedRemoval, isSourceSnapshotLocked
from ..CreateSDK.ServerBoilers import isIrrelevantNeighborChange
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules
from ..CreateSDK.Unobstructed import isUnobstructed
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Connectivity, ItemSilo
from ..Shared.InventoryPorts import planExtraction
from ..Shared.ItemSiloEcs import registerBlocks
from .EventListen import listenServerEvent
from .StructureCells import claimant, entityAt, isIntact

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 535
SLOTS = ItemSilo.SLOTS_PER_CELL

_hoppers = HopperIOHelper()
_unchecked = set()
_pending = set()
_rescan = {}
_fed = {"cells": [], "stale": True}
_structures = {}
_UNSEEN = object()


class _Structure(object):

    def __init__(self, dimensionId, positions, cells):
        self.cells = cells
        self._keys = [(pos, dimensionId) for pos in positions]
        self._ids = [comp.entity.id for comp in cells]
        self._raws = [_UNSEEN] * len(cells)
        self._summaries = [None] * len(cells)
        self._stocked = self._roomy = ()
        self._holders = {}

    def isWhole(self):
        index = getattr(ServerWorld(), "_posToEntity", None)
        return index is not None and list(map(index.get, self._keys)) == self._ids

    def look(self):
        raws = [comp._itemsStr for comp in self.cells]
        if raws == self._raws:
            return self
        for index, raw in enumerate(raws):
            if raw != self._raws[index]:
                self._summaries[index] = _summary(self.cells[index].items)
        self._raws = raws
        self._stocked = [index for index, summary in enumerate(self._summaries) if summary[0]]
        self._roomy = [index for index, summary in enumerate(self._summaries) if summary[1]]
        self._holders = {}
        for index, summary in enumerate(self._summaries):
            for name, least in summary[2].items():
                self._holders.setdefault(name, []).append((index, least))
        return self

    def roomy(self):
        return [self.cells[index] for index in self._roomy]

    def holders(self, name, below=None):
        return [self.cells[index] for index, least in self._holders.get(name, ()) if below is None or least < below]

    def __iter__(self):
        for index in self._stocked:
            for slot, item in enumerate(self.cells[index].items):
                yield index * SLOTS + slot, item


def _summary(items):
    stocked, roomy, least = False, False, {}
    for item in items:
        name = item.get("newItemName") if item else None
        count = int(item.get("count", 0) or 0) if item else 0
        stocked = stocked or count > 0
        roomy = roomy or not name or count <= 0
        if name:
            least[name] = min(count, least.get(name, count))
    return stocked, roomy, least


def _comp(pos, dimensionId):
    entity = ServerWorld().getEntityByPos(tuple(pos), dimensionId)
    return entity.getComponent(ItemSilo.COMPONENT) if entity else None


class _World(object):

    def __init__(self, dimensionId, removed=None, readOnly=False):
        self.dimensionId = dimensionId
        self.removed = removed
        self.readOnly = readOnly
        self.touched = set()

    def comp(self, pos):
        if self.removed is not None and pos == self.removed[0]:
            return self.removed[1]
        if self.readOnly:
            return _comp(pos, self.dimensionId)
        entity = entityAt(pos, self.dimensionId, (ItemSilo.SILO,))
        return entity.getComponent(ItemSilo.COMPONENT) if entity is not None else None

    def part(self, pos):
        comp = self.comp(pos)
        if comp is None:
            return None
        if comp.radius < 1 or comp.isSelfController():
            return Connectivity.Part(None, max(1, comp.radius), max(1, comp.length), ItemSilo.AXIS)
        return Connectivity.Part((comp.ctrlX, comp.ctrlY, comp.ctrlZ), comp.radius, comp.length, ItemSilo.AXIS)

    def setPart(self, pos, part):
        comp = self.comp(pos)
        if comp is None:
            return
        comp.ctrlX, comp.ctrlY, comp.ctrlZ = pos if part.controller is None else part.controller
        comp.radius, comp.length = part.width, part.height

    def changed(self, pos):
        self.touched.add(pos)

    def queue(self, cells):
        for cell in cells:
            self.comp(cell).radius = 0
            _pending.add((self.dimensionId, cell))


def _structure(world):
    return Connectivity.Structure(world, ItemSilo.MAX_WIDTH, ItemSilo.structureMaxLength)


def _refreshStates(world):
    stateComp = compFactory.CreateBlockState(levelId)
    for cell in world.touched:
        part = world.part(cell)
        states = dict(stateComp.GetBlockStates(cell, world.dimensionId) or {}) if part is not None else None
        if not states:
            continue
        wanted = dict(states)
        for state, delta in zip(ItemSilo.CONNECT_STATES, ItemSilo.OFFSETS):
            wanted[state] = Connectivity.contains(part.controller or cell, ItemSilo.AXIS, part.width, part.height,
                                                  ItemSilo.offset(cell, delta))
        wanted[ItemSilo.LARGE_STATE] = ItemSilo.isLarge(part.width)
        if wanted != states:
            stateComp.SetBlockStates(cell, wanted, world.dimensionId)


def _form(pos, dimensionId):
    world = _World(dimensionId)
    comp = world.comp(pos)
    if comp is None or comp.radius >= 1:
        return
    _structures.clear()
    world.queue(_structure(world).update(pos))
    if comp.radius < 1:
        world.setPart(pos, Connectivity.Part(None, 1, 1, ItemSilo.AXIS))
    world.changed(pos)
    _refreshStates(world)


def _split(pos, dimensionId, comp=None):
    _structures.clear()
    world = _World(dimensionId, None if comp is None else (pos, comp))
    loose = _structure(world).split(pos, removed=comp is not None)
    if comp is not None:
        world.removed = (pos, None)
    world.queue(loose)
    _refreshStates(world)


def _recordAt(pos, dimensionId):
    comp = _comp(pos, dimensionId)
    return ((comp.ctrlX, comp.ctrlY, comp.ctrlZ), ItemSilo.AXIS, comp.radius, comp.length) if comp is not None else None


def _check(pos, dimensionId):
    comp = _comp(pos, dimensionId)
    if comp is None:
        return
    recordAt = lambda cell: _recordAt(cell, dimensionId)
    if comp.radius < 1:
        cell = claimant(pos, recordAt)
        if cell is not None:
            _split(cell, dimensionId)
    elif isSourceSnapshotLocked(pos, dimensionId):
        return
    elif isIntact(pos, dimensionId, ItemSilo.SILO, recordAt(pos), recordAt):
        if comp.radius > 1 or comp.length > 1 or not _structure(_World(dimensionId, readOnly=True)).canGrow(pos):
            return
    elif comp.isSelfController():
        _split(pos, dimensionId)
    comp.ctrlX, comp.ctrlY, comp.ctrlZ = pos
    comp.radius, comp.length = 0, 1
    _pending.add((dimensionId, pos))


def _structureOf(pos, dimensionId):
    comp = _comp(pos, dimensionId)
    if comp is None:
        return None
    if comp.radius < 1 or comp.isSelfController():
        controller, width, height = tuple(pos), max(1, comp.radius), max(1, comp.length)
    else:
        controller, width, height = (comp.ctrlX, comp.ctrlY, comp.ctrlZ), comp.radius, comp.length
    key = (dimensionId, controller, width, height)
    structure = _structures.get(key)
    if structure is not None and structure.isWhole():
        return structure
    _structures.pop(key, None)
    positions, cells = Connectivity.cellsOf(controller, ItemSilo.AXIS, width, height), []
    for cell in positions:
        cellComp = _comp(cell, dimensionId)
        if cellComp is None:
            return None
        cells.append(cellComp)
    structure = _structures[key] = _Structure(dimensionId, positions, cells)
    return structure


def cellsOf(pos, dimensionId):
    structure = _structureOf(pos, dimensionId)
    return structure.cells if structure is not None else None


def _place(structure, itemDict, simulate):
    maxStack = getMaxStackSize(itemDict)
    structure.look()
    remaining = dict(itemDict)
    placed = []
    for step, cells in (("mergeLocal", structure.holders(itemDict.get("newItemName"), maxStack)),
                        ("fillEmptyLocal", structure.roomy())):
        for comp in cells:
            if remaining["count"] <= 0:
                return placed
            moved = getattr(comp, step)(remaining, maxStack, simulate)
            if moved > 0:
                placed.append((comp, moved))
                remaining["count"] -= moved
    return placed


def _take(structure, template, total, simulate):
    taken = []
    for comp in structure.holders(template["newItemName"]):
        if total <= 0:
            break
        moved = comp.extractLocal(template, total, simulate)
        if moved > 0:
            taken.append((comp, moved))
            total -= moved
    return taken


def _movingCells(structure, moving):
    if "insert" in moving:
        moves = _place(structure, moving["insert"], True)
    else:
        amount, predicate = moving["extract"]
        _plan, template, total = planExtraction(structure.look(), amount, predicate, False)
        moves = _take(structure, template, total, True) if template is not None and total > 0 else []
    cells = []
    for comp, _moved in moves:
        if comp not in cells:
            cells.append(comp)
    return cells


class CreateConnectedItemSiloHandler(FunnelContainerHandler):
    acceptsPredicate = True
    describesMovingCells = True

    def isContainer(self, containerPos, dimensionId, itemComp):
        return True

    def insertItem(self, containerPos, dimensionId, itemDict, itemComp, simulate=False, fromDirection=None):
        structure = _structureOf(containerPos, dimensionId)
        if structure is None or not itemDict or itemDict.get("count", 0) <= 0:
            return 0
        return sum(moved for _comp, moved in _place(structure, itemDict, simulate))

    def extractItem(self, containerPos, dimensionId, itemComp, amount=1, simulate=False, predicate=None, exactly=False):
        structure = _structureOf(containerPos, dimensionId)
        if structure is None:
            return {}
        _plan, template, total = planExtraction(structure.look(), amount, predicate, exactly)
        if template is None or total <= 0:
            return {}
        taken = sum(moved for _comp, moved in _take(structure, template, total, simulate))
        if taken <= 0:
            return {}
        template["count"] = taken
        return template

    def getContainerSize(self, containerPos, dimensionId, itemComp):
        cells = cellsOf(containerPos, dimensionId)
        return len(cells) * SLOTS if cells else 0

    def getAllSlots(self, containerPos, dimensionId, itemComp):
        structure = _structureOf(containerPos, dimensionId)
        return [(slot, item) for slot, item in structure.look() if item and item.get("count", 0) > 0] if structure else []

    def extractFromSlot(self, containerPos, dimensionId, itemComp, slot, amount, simulate=False):
        cells = cellsOf(containerPos, dimensionId)
        if not cells or not 0 <= slot < len(cells) * SLOTS:
            return 0
        comp = cells[slot // SLOTS]
        items = comp.items
        item = items[slot % SLOTS]
        if not item or item.get("count", 0) <= 0 or amount <= 0:
            return 0
        if comp.extractLocal(item, 1, True) <= 0:
            return 0
        taken = min(amount, item["count"])
        if not simulate:
            item = dict(item)
            item["count"] -= taken
            items[slot % SLOTS] = item if item["count"] > 0 else None
            comp.items = items
        return taken

    def describeTransactionEndpoints(self, containerPos, dimensionId, transactions, moving=None):
        structure = _structureOf(containerPos, dimensionId)
        if structure is None:
            return None
        out = []
        for comp in structure.cells if moving is None else _movingCells(structure, moving):
            descriptor = transactions.describe_ecs_entity(comp._entity)
            if descriptor is None:
                return None
            out.append(descriptor)
        return out or None


_handler = CreateConnectedItemSiloHandler()


def _hopperInsert(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    return lambda itemDict, simulate=False: _handler.insertItem(pos, dimensionId, itemDict, None, simulate)


def _hopperExtract(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    return lambda amount, simulate=False: _handler.extractItem(pos, dimensionId, None, amount, simulate) or None


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedItemSiloSystem(System):
        requiredComponents = [ItemSilo.COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateConnectedItemSiloSystem, self).onEntityAdded(entity)
            _structures.clear()
            _unchecked.add((entity.dimensionId, tuple(entity.blockPos)))
            _scanHoppers(entity)

        def onEntityRemoved(self, entity):
            _forget(entity)
            _onCellRemoved(entity)
            super(CreateConnectedItemSiloSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            if entity.getComponent(ItemSilo.COMPONENT) is not None:
                _forget(entity)
            super(CreateConnectedItemSiloSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            if _unchecked:
                for dimensionId, pos in sorted(_unchecked):
                    _unchecked.discard((dimensionId, pos))
                    _check(pos, dimensionId)
            if _pending:
                for dimensionId, pos in sorted(_pending):
                    _pending.discard((dimensionId, pos))
                    _form(pos, dimensionId)
            while _rescan:
                _scanHoppers(_rescan.popitem()[1])
            if _fed["stale"]:
                _fed.update(cells=[entity for entity in self._matchedEntities if _hoppers.hasNeighbors(tuple(entity.blockPos))],
                            stale=False)
            for entity in _fed["cells"]:
                if entity.active:
                    _hoppers.tick(tuple(entity.blockPos), entity.dimensionId, _hopperInsert(entity), _hopperExtract(entity))


class CreateConnectedItemSiloPlacement(PlacementRules):
    BLOCK_ID = ItemSilo.SILO

    def onPlace(self, args):
        face, playerId = args.get("face", -1), args.get("entityId", "")
        if face not in (0, 1) or isPlayerSneaking(args) or not playerId or compFactory.CreatePlayer(playerId) is None:
            return
        placed, dimensionId = (args["x"], args["y"], args["z"]), args.get("dimensionId", 0)
        clicked = ItemSilo.offset(placed, (0, -1 if face == 1 else 1, 0))
        part = _World(dimensionId).part(clicked)
        if part is None:
            return
        layer = ItemSilo.layerPlacement(part.controller or clicked, part.width, part.height, face, placed)
        if layer:
            placeLayerSoon(playerId, dimensionId, ItemSilo.SILO, 0, layer, placed, face,
                           unobstructed=isUnobstructed or None)


def _scanHoppers(entity):
    _hoppers.scanNeighbors(tuple(entity.blockPos), entity.dimensionId)
    _fed["stale"] = True


def _forget(entity):
    _structures.clear()
    _hoppers.clearCache(tuple(entity.blockPos))
    _rescan.pop(entity.id, None)
    _fed["stale"] = True


def _onCellRemoved(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    _unchecked.discard((dimensionId, pos))
    _pending.discard((dimensionId, pos))
    comp = entity.getComponent(ItemSilo.COMPONENT)
    if comp is None or isGuardedRemoval(pos, dimensionId) or isSourceSnapshotLocked(pos, dimensionId):
        return
    _split(pos, dimensionId, comp)
    itemComp = compFactory.CreateItem(levelId)
    center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
    for item in comp.iterStacks():
        itemComp.SpawnItemToLevel(item, dimensionId, center)
    comp.replaceItems([])


def _onNeighborChanged(args):
    if args.get("blockName") != ItemSilo.SILO or isIrrelevantNeighborChange(args):
        return
    entity = ServerWorld().getEntityByPos((args["posX"], args["posY"], args["posZ"]), args["dimensionId"])
    if entity is not None:
        _rescan[entity.id] = entity


def _onRestored(entity, _comp, _snapshot):
    _unchecked.add((entity.dimensionId, tuple(entity.blockPos)))


def captureMounted(pos, dimensionId):
    comp = _comp(pos, dimensionId)
    return comp.items if comp is not None else None


def restoreMounted(pos, dimensionId, items):
    comp = _comp(pos, dimensionId)
    if comp is None:
        return False
    comp.replaceItems(items)
    return True


def _registerMountedStorage(ctx):
    if not ctx.hasCapability("contraption_mounted_storage"):
        return
    result = ctx.ext.contraptions.registerMountedStorage(ItemSilo.SILO, captureMounted, restoreMounted)
    if not (result or {}).get("ok"):
        diagnostic("item silo not registered as mounted storage: %s" % (result or {}).get("error"))


def registerItemSilo(ctx):
    for container in (_structures, _rescan):
        container.clear()
    _fed["stale"] = True
    registerBlocks(ctx.ext)
    result = ctx.ext.registerFunnelContainer(ItemSilo.SILO, _handler, "self")
    if not (result or {}).get("ok"):
        diagnostic("item silo not registered as funnel container: %s" % (result or {}).get("error"))
    registerMultiBlockContainer(ItemSilo.SILO, ItemSilo.COMPONENT, "radius")
    registerSnapshotRestore(ItemSilo.COMPONENT, _onRestored)
    _registerMountedStorage(ctx)
    _registerSystem()
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
