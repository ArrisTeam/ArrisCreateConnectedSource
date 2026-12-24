# -*- coding: utf-8 -*-

import math

JE_BLOCKS = ("minecraft:crafting_table", "minecraft:stonecutter", "minecraft:grindstone", "minecraft:smithing_table",
             "minecraft:loom", "minecraft:cartography_table")
BLOCKS = JE_BLOCKS + ("minecraft:stonecutter_block",)
REACH_SQ = 64.0


def withinReach(foot, center):
    return sum((float(foot[axis]) - (math.floor(center[axis]) + 0.5)) ** 2 for axis in range(3)) <= REACH_SQ
