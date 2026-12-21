# -*- coding: utf-8 -*-

LAVA_INTERACTIONS = {}

LAVA_BLOCKS = ("minecraft:lava", "minecraft:flowing_lava")

VANILLA_REACTANTS = frozenset(("minecraft:water", "minecraft:flowing_water"))

NEIGHBOR_ORDER = ((0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))

LAVA_SOURCE_RESULT = "minecraft:obsidian"
LAVA_FLOWING_RESULT = "minecraft:cobblestone"
FLUID_CELL_RESULT = "minecraft:stone"
SOLID_RESULTS = frozenset((LAVA_SOURCE_RESULT, LAVA_FLOWING_RESULT, FLUID_CELL_RESULT))

KIND_LAVA = "lava"
KIND_FLUID = "fluid"


def fluidOf(blockName):
    if not blockName or ":" not in blockName:
        return None
    namespace, name = blockName.split(":", 1)
    if name.startswith("flowing_"):
        name = name[len("flowing_"):]
    fluid = namespace + ":" + name
    return fluid if fluid in LAVA_INTERACTIONS else None


def liquidBlocksOf(fluid):
    namespace, name = fluid.split(":", 1)
    return [fluid, namespace + ":flowing_" + name]


def liquidBlocks():
    out = []
    for fluid in sorted(LAVA_INTERACTIONS):
        out.extend(liquidBlocksOf(fluid))
    return out


def listenedBlocks():
    return list(LAVA_BLOCKS) + liquidBlocks()


def removalKind(blockName):
    if blockName in LAVA_BLOCKS:
        return KIND_LAVA
    if fluidOf(blockName):
        return KIND_FLUID
    return None


def solidified(kind, cellName, aboveName):
    if kind == KIND_LAVA:
        if cellName == LAVA_SOURCE_RESULT:
            return True
        if cellName == LAVA_FLOWING_RESULT:
            return False
        return None
    if kind == KIND_FLUID and cellName == FLUID_CELL_RESULT and aboveName in LAVA_BLOCKS:
        return False
    return None


def reactionResult(nameAt, isSource):
    for dx, dy, dz in NEIGHBOR_ORDER:
        name = nameAt(dx, dy, dz)
        fluid = fluidOf(name)
        if fluid:
            return LAVA_INTERACTIONS[fluid][0 if isSource else 1]
        if name in VANILLA_REACTANTS:
            return None
    return None
