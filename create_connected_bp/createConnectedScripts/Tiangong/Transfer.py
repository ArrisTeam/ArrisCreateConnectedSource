# -*- coding: utf-8 -*-

import copy

from ..Shared import (Brake, Connectivity, Dashboard, FluidVessel, InventoryPorts, ItemSilo, KineticBattery, KineticBridge,
                      LinkedTransmitters, OverstressClutch, PulseGenerator, SpeedClutches)

FIELDS = {
    Brake.COMPONENT: ("powered",),
    SpeedClutches.COMPONENT: ("threshold", "direction"),
    OverstressClutch.COMPONENT: ("maxDelay", "delay", "clutchState", "powered"),
    KineticBattery.COMPONENT: ("charge", "direction"),
    KineticBridge.COMPONENT: ("setting",),
    LinkedTransmitters.COMPONENT: ("freqFirst", "freqLast", "pressTicks"),
    PulseGenerator.COMPONENT: ("program", "runtime"),
    Dashboard.COMPONENT: ("line0", "line1", "line2", "line3", "color", "glowing"),
    ItemSilo.COMPONENT: ("ctrlX", "ctrlY", "ctrlZ", "radius", "length", "_itemsStr"),
    FluidVessel.COMPONENT: ("ctrlX", "ctrlY", "ctrlZ", "width", "height", "window", "axis", "fluidName", "fluidAmount",
                            "fluidAux", "fluidNbt"),
    "AnalogLeverComponent": ("state", "lastChange"),
    "ChuteComponent": ("shape", "_itemDataStr", "itemPosition"),
    InventoryPorts.COMPONENT: ("powered",),
    InventoryPorts.BRIDGE_COMPONENT: ("powered",),
}


def readCell(name, pos, dimension):
    from ..CreateSDK.ServerKinetics import ServerWorld

    entity = ServerWorld().getEntityByPos(tuple(pos), dimension)
    if entity is None or not entity.active or entity.blockName != name:
        return None
    out = {}
    for componentName, fields in FIELDS.items():
        component = entity.getComponent(componentName)
        if component is None:
            continue
        for field in fields:
            if hasattr(component, field):
                out[componentName + ":" + field] = copy.deepcopy(getattr(component, field))
    if name == PulseGenerator.BLOCK:
        _readRuntime(entity, out)
    elif name == InventoryPorts.BRIDGE:
        from .Routing import readFilters
        readFilters(entity, out)
    return out


def _readRuntime(entity, out):
    from ..Server.PulseGenerator import _units

    unit = _units.get(entity.id)
    if unit is not None:
        out[PulseGenerator.COMPONENT + ":runtime"] = PulseGenerator.packRuntime(unit.machine)


def acquire(token, positions, dimension):
    from ..CreateSDK.RemovalGuards import installSourceSnapshotGuard, isSourceSnapshotLocked

    cells = [tuple(pos) for pos in positions]
    if any(isSourceSnapshotLocked(cell, dimension) for cell in cells):
        return False
    installSourceSnapshotGuard(token, [{"sourcePos": cell, "sourceDimension": dimension} for cell in cells])
    return True


def release(token):
    from ..CreateSDK.RemovalGuards import releaseSourceSnapshotGuard

    releaseSourceSnapshotGuard(token)


def members(name, fields, pos):
    silo = name == ItemSilo.SILO
    prefix = (ItemSilo.COMPONENT if silo else FluidVessel.COMPONENT) + ":"
    width = int(fields.get(prefix + ("radius" if silo else "width"), 0))
    if width < 1:
        return [tuple(pos)]
    length = int(fields.get(prefix + ("length" if silo else "height"), 1))
    axis = ItemSilo.AXIS if silo else fields.get(prefix + "axis")
    maximum = ItemSilo.maxLength(width) if silo else FluidVessel.maxLength(axis, width)
    controller = [fields.get(prefix + "ctrl" + letter) for letter in "XYZ"]
    if (width > FluidVessel.MAX_WIDTH or not 1 <= length <= maximum or None in controller
            or not (silo or axis in FluidVessel.AXES)):
        raise ValueError("invalid storage extent")
    return sorted(Connectivity.cellsOf(tuple(int(value) for value in controller), axis, width, length))


class _Cells(object):

    def __init__(self, entries, creative):
        self.parts = {pos: Connectivity.Part(None, 1, 1, axis) for pos, axis, _fluid in entries}
        self.contents = {pos: fluid for pos, _axis, fluid in entries}
        self.isCreative = creative
        self.pending = set(self.parts)

    def part(self, pos):
        return self.parts.get(pos)

    def setPart(self, pos, part):
        self.parts[pos] = part
        self.pending.discard(pos)

    def changed(self, pos):
        pass

    def fluid(self, pos):
        return self.contents.get(pos)

    def setFluid(self, pos, key, amount):
        self.contents[pos] = (key, amount) if key and amount else None

    def creative(self, pos):
        return self.isCreative


def partitions(name, entries):
    cells = _Cells(entries, name == FluidVessel.CREATIVE_VESSEL)
    if name == ItemSilo.SILO:
        structure = Connectivity.Structure(cells, ItemSilo.MAX_WIDTH, ItemSilo.structureMaxLength)
    else:
        structure = Connectivity.Structure(cells, FluidVessel.MAX_WIDTH, FluidVessel.maxLength, FluidVessel.PER_BLOCK)
    for _tick in range(len(cells.parts)):
        for pos in sorted(cells.pending):
            if pos in cells.pending:
                cells.pending.discard(pos)
                cells.pending.update(structure.update(pos))
        if not cells.pending:
            break
    groups = {}
    for pos, part in cells.parts.items():
        groups.setdefault(part.controller or pos, []).append(pos)
    return [sorted(group) for _controller, group in sorted(groups.items())]
