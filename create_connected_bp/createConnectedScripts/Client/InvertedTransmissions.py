# -*- coding: utf-8 -*-

from ..CreateSDK.ClientPlacements import ClutchPlacement
from ..Shared.InvertedTransmissions import INVERTED_CLUTCH, INVERTED_GEARSHIFT, registerBlocks


class InvertedClutchPlacement(ClutchPlacement):
    BLOCK_ID = INVERTED_CLUTCH


class InvertedGearshiftPlacement(ClutchPlacement):
    BLOCK_ID = INVERTED_GEARSHIFT


def registerInvertedTransmissionsClient(ctx):
    registerBlocks(ctx.ext)
