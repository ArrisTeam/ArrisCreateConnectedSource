# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Redstone.DirectedBlocks')
_b1 = ModuleBinding('Content.Server.Interactions.WrenchInteraction')

placementStates = _b0.bind('placementStates')
_playWrenchRotateSound = _b1.bind('_playWrenchRotateSound')
