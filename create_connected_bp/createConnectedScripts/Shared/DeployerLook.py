# -*- coding: utf-8 -*-

_LEVEL = ("south", "west", "down", "up", "east", "north")
_UPRIGHT = {"up": ("up", "south", "west", "east", "north", "down"), "down": ("down", "south", "west", "east", "north", "up")}


def nearestDirections(facing):
    return _UPRIGHT.get(facing, _LEVEL)


def horizontalDirection(facing):
    return "east" if facing in _UPRIGHT else facing
