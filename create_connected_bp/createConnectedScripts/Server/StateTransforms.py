# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerGearboxes import addGearboxPair
from ..Shared import FluidVessel, Gearboxes, InventoryPorts, PulseGenerator


def _gearboxTransform(blockName):
    return lambda states, transform: Gearboxes.transformStates(blockName, states, transform)


def _transforms():
    out = [(name, _gearboxTransform(name)) for name in (Gearboxes.BRASS, Gearboxes.VERTICAL_BRASS)]
    out.append((PulseGenerator.BLOCK, PulseGenerator.transformStates))
    out.append((InventoryPorts.PORT, InventoryPorts.transformPortStates))
    out.extend((name, FluidVessel.transformStates) for name in FluidVessel.BLOCKS)
    return out


def registerStateTransforms(ctx):
    for horizontal, vertical in Gearboxes.PAIRS.values():
        addGearboxPair(horizontal, vertical)
    if not ctx.hasCapability("block_state_transforms"):
        return
    for blockName, transform in _transforms():
        result = ctx.ext.schematic.registerStateTransform(blockName, transform)
        if not (result or {}).get("ok"):
            diagnostic("state transform not registered: %s %s" % (blockName, (result or {}).get("error")))
