# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Funnels import FunnelContainerHandler
from ..CreateSDK.Inventory import HopperIOHelper, getMaxStackSize
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.RemovalGuards import isGuardedRemoval, isSourceSnapshotLocked
from ..CreateSDK.ServerKinetics import ServerWorld
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Connectivity, ItemSilo
from ..Shared.InventoryPorts import planExtraction
from ..Shared.ItemSiloEcs import registerBlocks
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 535
SLOTS = ItemSilo.SLOTS_PER_CELL

_hoppers = HopperIOHelper()
_unchecked = set()
_pending = set()


def _comp(pos, dimensionId):
    entity = ServerWorld().getEntityByPos(tuple(pos), dimensionId)
    return entity.getComponent(ItemSilo.COMPONENT) if entity else None


class _World(object):

    def __init__(self, dimensionId):
        self.dimensionId = dimensionId
        self.touched = set()

    def part(self, pos):
        comp = _comp(pos, self.dimensionId)
        if comp is None:
            return None
        if comp.radius < 1 or comp.isSelfController():
            return Connectivity.Part(None, max(1, comp.radius), max(1, comp.length), ItemSilo.AXIS)
        return Connectivity.Part((comp.ctrlX, comp.ctrlY, comp.ctrlZ), comp.radius, comp.length, ItemSilo.AXIS)

    def setPart(self, pos, part):
        comp = _comp(pos, self.dimensionId)
        if comp is None:
            return
        controller = tuple(pos) if part.controller is None else part.controller
        comp.ctrlX, comp.ctrlY, comp.ctrlZ = controller
        comp.radius, comp.length = part.width, part.height

    def changed(self, pos):
        self.touched.add(tuple(pos))


def _sameStructure(world, pos, other):
    a, b = world.part(pos), world.part(other)
    if a is None or b is None:
        return False
    return (a.controller or tuple(pos)) == (b.controller or tuple(other))


def _refreshStates(world, cells):
    stateComp = compFactory.CreateBlockState(levelId)
    around = set()
    for cell in cells:
        around.add(cell)
        around.update(ItemSilo.offset(cell, delta) for delta in ItemSilo.OFFSETS)
    for cell in around:
        part = world.part(cell)
        if part is None:
            continue
        controller = world.part(part.controller) if part.controller else part
        states = dict(stateComp.GetBlockStates(cell, world.dimensionId) or {})
        if not states:
            continue
        wanted = dict(states)
        for name, state, delta in zip(ItemSilo.DIRECTIONS, ItemSilo.CONNECT_STATES, ItemSilo.OFFSETS):
            wanted[state] = _sameStructure(world, cell, ItemSilo.offset(cell, delta))
        wanted[ItemSilo.LARGE_STATE] = ItemSilo.isLarge(controller.width if controller else 1)
        if wanted != states:
            stateComp.SetBlockStates(cell, wanted, world.dimensionId)


def _form(pos, dimensionId):
    world = _World(dimensionId)
    if world.part(pos) is None:
        return
    Connectivity.Structure(world, ItemSilo.MAX_WIDTH, ItemSilo.structureMaxLength).formMulti(tuple(pos))
    _refreshStates(world, world.touched | {tuple(pos)})


def _splitAround(pos, dimensionId, comp):
    pos = tuple(pos)
    if comp.radius < 1 or (comp.radius == 1 and comp.length == 1):
        return
    controller = pos if comp.isSelfController() else (comp.ctrlX, comp.ctrlY, comp.ctrlZ)
    loose = set()
    for cell in Connectivity.cellsOf(controller, ItemSilo.AXIS, comp.radius, comp.length):
        cellComp = _comp(cell, dimensionId) if cell != pos else None
        if cellComp is None or (cellComp.ctrlX, cellComp.ctrlY, cellComp.ctrlZ) != controller:
            continue
        cellComp.ctrlX, cellComp.ctrlY, cellComp.ctrlZ = cell
        cellComp.radius, cellComp.length = 1, 1
        loose.add(cell)
        _pending.add((dimensionId, cell))
    _refreshStates(_World(dimensionId), loose)


def _check(pos, dimensionId):
    entity = ServerWorld().getEntityByPos(tuple(pos), dimensionId)
    comp = entity.getComponent(ItemSilo.COMPONENT) if entity else None
    if comp is None or _validate(entity, comp):
        return
    comp.ctrlX, comp.ctrlY, comp.ctrlZ = pos
    comp.radius, comp.length = 0, 1
    _pending.add((dimensionId, pos))


def _validate(entity, comp):
    if comp.radius < 1:
        return False
    if comp.isSelfController():
        return True
    block = compFactory.CreateBlockInfo(levelId).GetBlockNew((comp.ctrlX, comp.ctrlY, comp.ctrlZ), entity.dimensionId)
    return not block or block.get("name") == ItemSilo.SILO


def cellsOf(pos, dimensionId):
    comp = _comp(pos, dimensionId)
    if comp is None:
        return None
    if comp.radius < 1 or comp.isSelfController():
        controller, width, height = tuple(pos), max(1, comp.radius), max(1, comp.length)
    else:
        controller, width, height = (comp.ctrlX, comp.ctrlY, comp.ctrlZ), comp.radius, comp.length
    out = []
    for cell in Connectivity.cellsOf(controller, ItemSilo.AXIS, width, height):
        cellComp = _comp(cell, dimensionId)
        if cellComp is None:
            return None
        out.append(cellComp)
    return out


def _slots(cells):
    return [(index * SLOTS + slot, item) for index, comp in enumerate(cells) for slot, item in enumerate(comp.items)]


class CreateConnectedItemSiloHandler(FunnelContainerHandler):
    acceptsPredicate = True

    def isContainer(self, containerPos, dimensionId, itemComp):
        return True

    def insertItem(self, containerPos, dimensionId, itemDict, itemComp, simulate=False, fromDirection=None):
        cells = cellsOf(containerPos, dimensionId)
        if not cells or not itemDict or itemDict.get("count", 0) <= 0:
            return 0
        maxStack = getMaxStackSize(itemDict)
        remaining = dict(itemDict)
        inserted = 0
        for step in ("mergeLocal", "fillEmptyLocal"):
            for comp in cells:
                if remaining["count"] <= 0:
                    return inserted
                moved = getattr(comp, step)(remaining, maxStack, simulate)
                inserted += moved
                remaining["count"] -= moved
        return inserted

    def extractItem(self, containerPos, dimensionId, itemComp, amount=1, simulate=False, predicate=None, exactly=False):
        cells = cellsOf(containerPos, dimensionId)
        if not cells:
            return {}
        plan, template, total = planExtraction(_slots(cells), amount, predicate, exactly)
        if template is None or total <= 0:
            return {}
        if not simulate:
            left = total
            for comp in cells:
                if left <= 0:
                    break
                left -= comp.extractLocal(template, left, False)
        template["count"] = total
        return template

    def getContainerSize(self, containerPos, dimensionId, itemComp):
        cells = cellsOf(containerPos, dimensionId)
        return len(cells) * SLOTS if cells else 0

    def getAllSlots(self, containerPos, dimensionId, itemComp):
        cells = cellsOf(containerPos, dimensionId)
        return [(slot, item) for slot, item in _slots(cells) if item and item.get("count", 0) > 0] if cells else []

    def extractFromSlot(self, containerPos, dimensionId, itemComp, slot, amount, simulate=False):
        cells = cellsOf(containerPos, dimensionId)
        if not cells or not 0 <= slot < len(cells) * SLOTS:
            return 0
        comp = cells[slot // SLOTS]
        items = comp.items
        item = items[slot % SLOTS]
        if not item or item.get("count", 0) <= 0 or amount <= 0:
            return 0
        taken = min(amount, item["count"])
        if not simulate:
            item = dict(item)
            item["count"] -= taken
            items[slot % SLOTS] = item if item["count"] > 0 else None
            comp.items = items
        return taken

    def describeTransactionEndpoints(self, containerPos, dimensionId, transactions):
        cells = cellsOf(containerPos, dimensionId)
        if cells is None:
            return None
        out = []
        for comp in cells:
            descriptor = transactions.describe_ecs_entity(comp._entity)
            if descriptor is None:
                return None
            out.append(descriptor)
        return out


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
            pos = tuple(entity.blockPos)
            _unchecked.add((entity.dimensionId, pos))
            _hoppers.scanNeighbors(pos, entity.dimensionId)

        def onEntityRemoved(self, entity):
            _hoppers.clearCache(tuple(entity.blockPos))
            _onCellRemoved(entity)
            super(CreateConnectedItemSiloSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            _hoppers.clearCache(tuple(entity.blockPos))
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
            for entity in list(self._matchedEntities):
                pos = tuple(entity.blockPos)
                if entity.active and _hoppers.hasNeighbors(pos):
                    _hoppers.tick(pos, entity.dimensionId, _hopperInsert(entity), _hopperExtract(entity))


def _onCellRemoved(entity):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    _unchecked.discard((dimensionId, pos))
    _pending.discard((dimensionId, pos))
    comp = entity.getComponent(ItemSilo.COMPONENT)
    if comp is None or isGuardedRemoval(pos, dimensionId) or isSourceSnapshotLocked(pos, dimensionId):
        return
    _splitAround(pos, dimensionId, comp)
    itemComp = compFactory.CreateItem(levelId)
    center = (pos[0] + 0.5, pos[1] + 0.5, pos[2] + 0.5)
    for item in comp.iterStacks():
        itemComp.SpawnItemToLevel(item, dimensionId, center)
    comp.items = []


def _onNeighborChanged(args):
    if args.get("blockName") != ItemSilo.SILO:
        return
    entity = ServerWorld().getEntityByPos((args["posX"], args["posY"], args["posZ"]), args["dimensionId"])
    if entity is not None:
        _hoppers.scanNeighbors(tuple(entity.blockPos), entity.dimensionId)


def registerItemSilo(ctx):
    registerBlocks(ctx.ext)
    result = ctx.ext.registerFunnelContainer(ItemSilo.SILO, _handler, "self")
    if not (result or {}).get("ok"):
        diagnostic("item silo not registered as funnel container: %s" % (result or {}).get("error"))
    _registerSystem()
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
