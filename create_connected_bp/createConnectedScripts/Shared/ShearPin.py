# -*- coding: utf-8 -*-

SHEAR_PIN = "create_connected:shear_pin"
COMPONENT = "CreateConnectedShearPinComponent"
POLE_BLOCKS = ("create:shaft", "create:powered_shaft")

RANDOM_DELAY = 5
SMOKE_PARTICLE = "create_connected:shear_pin_smoke"
SMOKE_COUNT = 5
SMOKE_SPREAD = 0.1


def countdown(pending, overstressed, roll):
    if not overstressed:
        return None, False
    if pending is None:
        pending = roll
    if pending <= 0:
        return None, True
    return pending - 1, False
