# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.Placements.Client')
_b1 = ModuleBinding('Content.Shared.BlockStateDecoder')

PlacementRules = _b0.bind('PlacementRules')
getBlockStatesFromAux = _b1.bind('getBlockStatesFromAux')
