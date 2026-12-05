# -*- coding: utf-8 -*-

SILO = "create_connected:item_silo"
COMPONENT = "CreateConnectedItemSiloComponent"
SLOTS_PER_CELL = 20
MAX_WIDTH = 3
AXIS = "y"

DIRECTIONS = ("down", "up", "north", "south", "west", "east")
OFFSETS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))
CONNECT_STATES = tuple("create_connected:" + name for name in DIRECTIONS)
LARGE_STATE = "create:large"
VAULT_FACE_OF = {"up": "east", "down": "west", "west": "up", "east": "down", "north": "north", "south": "south"}
VAULT_MASK_ORDER = ("down", "up", "north", "south", "east", "west")


def maxLength(width):
    return 3 * width


def structureMaxLength(axis, width):
    return maxLength(width)


def isLarge(width):
    return width > 2


def offset(pos, delta):
    return (pos[0] + delta[0], pos[1] + delta[1], pos[2] + delta[2])


def vaultMask(connections):
    vault = {VAULT_FACE_OF[name]: bool(connections.get(name)) for name in DIRECTIONS}
    return "".join("1" if vault[name] else "0" for name in VAULT_MASK_ORDER)
