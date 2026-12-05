# -*- coding: utf-8 -*-

from ..CreateSDK.ClientPlacements import ShaftPlacement
from ..Shared.ShearPin import SHEAR_PIN
from ..Shared.ShearPinEcs import registerBlocks


class ShearPinPlacement(ShaftPlacement):
    BLOCK_ID = SHEAR_PIN


def registerShearPinClient(ctx):
    registerBlocks(ctx.ext)
