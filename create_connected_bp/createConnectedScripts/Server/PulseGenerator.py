# -*- coding: utf-8 -*-

import random

from ..CreateSDK.ContraptionStorage import registerSnapshotRestore
from ..CreateSDK.Diodes import shapeOutput
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Faces import diodeInputFace, diodeOutputFace, latchSideFaces
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerInteractions import onBlock
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..CreateSDK.ServerRedstone import (breakIfNoRigidFloor, getBlockStates, hasRigidFloor, horizontalPlacementFacing,
                                        inputFrom, rebuild, writeStates)
from ..CreateSDK.ServerRpc import positional, rpcEndpoint
from ..CreateSDK.WorldEffects import particleAt
from ..QuModLibs.Server import AllowCall, Call, InjectHttpPlayerId, levelId, serverApi
from ..Shared import PulseGenerator
from ..Shared.PulseGeneratorEcs import registerBlocks
from . import Advancements
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 43
SAVE_INTERVAL = 20
SMOKE_PARTICLE = "minecraft:basic_smoke_particle"
SMOKE_SPREAD = 0.1
WRENCH = "create:wrench"
OPEN_API = "CreateConnectedOpenPulseGenerator"
_TEXT = (type(""), type(u""))
_AIR = {"name": "minecraft:air", "aux": 0}
_DESTROY = 1
_DEPLOYED_FACING = {2: "north", 3: "south", 4: "west", 5: "east"}
_VERTICAL_DEPLOYED_FACING = "west"

_units = {}
_byPos = {}


class _Unit(object):

    def __init__(self, entityId, pos, dimensionId, facing, machine):
        self.entityId = entityId
        self.pos = pos
        self.dimensionId = dimensionId
        self.inputFace = diodeInputFace(facing)
        self.outputFace = diodeOutputFace(facing)
        self.sideFaces = latchSideFaces(facing)
        self.machine = machine
        self.written = None
        self.saved = None
        self.phase = hash(entityId) % SAVE_INTERVAL


def _forget(entityId):
    unit = _units.pop(entityId, None)
    if unit is not None and _byPos.get((unit.pos, unit.dimensionId)) is unit:
        del _byPos[(unit.pos, unit.dimensionId)]


def _signalTo(blockPos, dimensionId, face):
    pos = tuple(blockPos)
    unit = _byPos.get((pos, dimensionId))
    if unit is not None:
        return unit.machine.published if face == unit.outputFace else 0
    states = getBlockStates(pos, dimensionId) or {}
    facing = states.get(PulseGenerator.FACING_STATE)
    if facing not in PulseGenerator.HORIZONTAL_FACINGS or face != diodeOutputFace(facing):
        return 0
    return int(states.get(PulseGenerator.SIGNAL_STATE, 0) or 0)


def _flush(comp):
    entity = getattr(comp, "_entity", None)
    unit = _units.get(entity.id) if entity is not None else None
    if unit is not None:
        comp.runtime = unit.saved = PulseGenerator.packRuntime(unit.machine)


def _sample(unit):
    back = inputFrom(unit.pos, unit.dimensionId, unit.inputFace)
    side = any(inputFrom(unit.pos, unit.dimensionId, face) > 0 for face in unit.sideFaces)
    return back, side


def _load(entity):
    comp = entity.getComponent(PulseGenerator.COMPONENT) if entity is not None and entity.active else None
    if comp is None or entity.blockPos is None:
        return
    pos = tuple(int(v) for v in entity.blockPos)
    states = getBlockStates(pos, entity.dimensionId) or {}
    facing = states.get(PulseGenerator.FACING_STATE)
    if facing not in PulseGenerator.HORIZONTAL_FACINGS:
        return
    machine = PulseGenerator.Machine(PulseGenerator.parseProgram(comp.program))
    PulseGenerator.unpackRuntime(machine, comp.runtime)
    machine.published = machine.output
    _forget(entity.id)
    unit = _Unit(entity.id, pos, entity.dimensionId, facing, machine)
    PulseGenerator.align(machine, *_sample(unit))
    unit.written = (int(states.get(PulseGenerator.SIGNAL_STATE, 0) or 0), bool(states.get(PulseGenerator.POWERED_STATE)),
                    bool(states.get(PulseGenerator.RESET_STATE)))
    unit.saved = comp.runtime
    _units[entity.id] = unit
    _byPos[(pos, entity.dimensionId)] = unit


def _onRestored(entity, _comp, _snapshot):
    if entity.id in _units:
        _load(entity)


def _external(machine):
    if not shapeOutput(machine, machine.output > 0):
        return 0
    if machine.output > 0:
        machine.level = machine.output
    return machine.level


def _write(unit):
    machine = unit.machine
    key = (_external(machine), machine.lastBack > 0, bool(machine.lastSide))
    if key == unit.written:
        return
    writeStates(unit.pos, unit.dimensionId, {PulseGenerator.SIGNAL_STATE: key[0], PulseGenerator.POWERED_STATE: key[1],
                                             PulseGenerator.RESET_STATE: key[2]})
    unit.written = key


def _smoke(unit):
    if random.random() >= PulseGenerator.SMOKE_CHANCE:
        return
    for _ in range(2):
        particleAt(unit.dimensionId, (unit.pos[0] + 0.5 + random.uniform(-SMOKE_SPREAD, SMOKE_SPREAD), unit.pos[1],
                                      unit.pos[2] + 0.5 + random.uniform(-SMOKE_SPREAD, SMOKE_SPREAD)), SMOKE_PARTICLE)


def _save(unit, comp, tick):
    packed = PulseGenerator.packRuntime(unit.machine)
    if packed == unit.saved:
        return
    if PulseGenerator.resting(unit.machine) or tick % SAVE_INTERVAL == unit.phase:
        comp.runtime = unit.saved = packed


def setProgram(entity, program):
    comp = entity.getComponent(PulseGenerator.COMPONENT) if entity is not None else None
    if comp is None:
        return False
    program = PulseGenerator.normalize(program)
    comp.program = PulseGenerator.serializeProgram(program)
    unit = _units.get(entity.id)
    if unit is not None:
        unit.machine.setProgram(program)
        comp.runtime = unit.saved = PulseGenerator.packRuntime(unit.machine)
    else:
        comp.runtime = ""
    return True


def _onUse(ctx):
    if ctx.handItemName == WRENCH or (ctx.sneaking and not ctx.isEmpty):
        return None
    entity = ServerWorld().getEntityByPos(tuple(int(v) for v in ctx.blockPos), ctx.dimensionId)
    comp = entity.getComponent(PulseGenerator.COMPONENT) if entity is not None else None
    if comp is None:
        return None
    if ctx.playerId in (serverApi.GetPlayerList() or ()):
        Call(ctx.playerId, OPEN_API, {"pos": [int(v) for v in entity.blockPos], "dimensionId": entity.dimensionId,
                                      "rows": [list(row) for row in PulseGenerator.parseProgram(comp.program)]})
    return True


def _isInt(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _validRows(blockPos, dimensionId, rows):
    if not isinstance(rows, (list, tuple)) or len(rows) > PulseGenerator.CAPACITY:
        return False
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            return False
        if not isinstance(row[0], _TEXT) or len(row[0]) > 32 or not _isInt(row[1]) or not _isInt(row[2]):
            return False
    return True


def _registerEndpoint():
    @rpcEndpoint(locate=positional(0, 1), target=PulseGenerator.COMPONENT, values=_validRows,
                 channel=(AllowCall, InjectHttpPlayerId))
    def CreateConnectedConfigurePulseGenerator(playerId, blockPos, dimensionId, rows):
        setProgram(ServerWorld().getEntityByPos(tuple(int(v) for v in blockPos), dimensionId), rows)


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedPulseGeneratorSystem(System):
        requiredComponents = [PulseGenerator.COMPONENT]

        def __init__(self, world):
            super(CreateConnectedPulseGeneratorSystem, self).__init__(world)
            self._pending = set()
            self._tick = 0

        def onEntityAdded(self, entity):
            super(CreateConnectedPulseGeneratorSystem, self).onEntityAdded(entity)
            self._pending.add(entity.id)

        def onEntityRemoved(self, entity):
            self._pending.discard(entity.id)
            _forget(entity.id)
            super(CreateConnectedPulseGeneratorSystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            self._pending.discard(entity.id)
            _forget(entity.id)
            super(CreateConnectedPulseGeneratorSystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            self._tick += 1
            if self._pending:
                pending, self._pending = self._pending, set()
                for entityId in pending:
                    _load(self._world.getEntity(entityId))
            active = []
            for entityId, unit in list(_units.items()):
                entity = self._world.getEntity(entityId)
                if entity is not None and entity.active:
                    unit.machine.published = unit.machine.output
                    active.append((unit, entity))
            samples = [_sample(unit) for unit, _entity in active]
            for (unit, entity), (back, side) in zip(active, samples):
                PulseGenerator.step(unit.machine, back, side)
                _write(unit)
                if unit.machine.overloaded:
                    _smoke(unit)
                if unit.machine.endless:
                    Advancements.awardOwner(entity)
                comp = entity.getComponent(PulseGenerator.COMPONENT)
                if comp is not None:
                    _save(unit, comp, self._tick)


class CreateConnectedPulseGeneratorPlacement(PlacementRules):
    BLOCK_ID = PulseGenerator.BLOCK

    def onPlace(self, args):
        facing = horizontalPlacementFacing(args)
        if facing is None:
            return
        if not hasRigidFloor((args["x"], args["y"], args["z"]), args.get("dimensionId", 0)):
            args["cancel"] = True
            return
        aux = getAuxFromBlockStates(self.BLOCK_ID, {PulseGenerator.FACING_STATE: facing, PulseGenerator.SIGNAL_STATE: 0,
                                                    PulseGenerator.POWERED_STATE: False, PulseGenerator.RESET_STATE: False})
        if aux is not None:
            args["auxData"] = aux


def _onNeighborChanged(args):
    if args.get("blockName") != PulseGenerator.BLOCK or breakIfNoRigidFloor(args):
        return
    unit = _byPos.get(((args["posX"], args["posY"], args["posZ"]), args["dimensionId"]))
    if unit is not None:
        unit.machine.notified = True


def _onDeployerPlaced(placed):
    facing = _DEPLOYED_FACING.get(placed.face, _VERTICAL_DEPLOYED_FACING)
    ServerWorld().scheduleTick(placed.pos, placed.dimensionId, 1, _settleDeployed, facing)


def _settleDeployed(blockPos, dimensionId, facing):
    if not hasRigidFloor(blockPos, dimensionId):
        compFactory.CreateBlockInfo(levelId).SetBlockNew(blockPos, _AIR, _DESTROY, dimensionId, True, True)
        return
    states = dict(getBlockStates(blockPos, dimensionId) or {})
    if states.get(PulseGenerator.FACING_STATE) != facing:
        states[PulseGenerator.FACING_STATE] = facing
        rebuild(blockPos, dimensionId, states)


def _attachedBelow(cell):
    return cell.direction == "down" if cell.blockName == PulseGenerator.BLOCK else None


def _report(what, result):
    if not (result or {}).get("ok"):
        diagnostic("pulse generator %s not registered: %s" % (what, (result or {}).get("error")))


def _registerPlacing(ctx):
    ext = ctx.ext
    if ctx.hasCapability("deployer_placed_block"):
        _report("deployer placement", ext.deployers.registerPlacedBlock(PulseGenerator.BLOCK, _onDeployerPlaced))
    if ctx.hasCapability("brittle_blocks"):
        _report("brittle block", ext.registerBrittleBlock(PulseGenerator.BLOCK))
    if ctx.hasCapability("contraption_movement_checks"):
        _report("floor attachment", ext.contraptions.registerMovementChecks(PulseGenerator.BLOCK, attached=_attachedBelow))


def registerPulseGenerator(ctx):
    ext = ctx.ext
    registerBlocks(ext)
    _registerSystem()
    result = ext.redstone.registerSignalSource(PulseGenerator.BLOCK, _signalTo)
    if not (result or {}).get("ok"):
        raise RuntimeError("pulse generator signal source not registered: %s" % (result or {}).get("error"))
    if ctx.hasCapability("snapshot_flush"):
        ext.registerSnapshotFlush(PulseGenerator.COMPONENT, _flush)
    if ctx.hasCapability("schematic_block_rules"):
        ext.schematic.registerSafeFields(PulseGenerator.COMPONENT, ("program",))
    registerSnapshotRestore(PulseGenerator.COMPONENT, _onRestored)
    _registerPlacing(ctx)
    listenServerEvent("BlockNeighborChangedServerEvent", _onNeighborChanged)
    onBlock(PulseGenerator.BLOCK, cancelUI=True, sneakBypass=True)(_onUse)
    _registerEndpoint()
