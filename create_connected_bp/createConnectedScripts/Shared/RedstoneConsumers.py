# -*- coding: utf-8 -*-

from .Copycats import FENCE_GATE, blockNames

CONSUMER_BLOCKS = frozenset((
    "create_connected:brake",
    "create_connected:inventory_access_port",
    "create_connected:inventory_bridge",
    "create_connected:inverted_clutch",
    "create_connected:inverted_gearshift",
    "create_connected:kinetic_battery",
    "create_connected:overstress_clutch",
))
COPYCAT_GATES = frozenset(blockNames(FENCE_GATE))
ALL_CONSUMER_BLOCKS = CONSUMER_BLOCKS | COPYCAT_GATES
