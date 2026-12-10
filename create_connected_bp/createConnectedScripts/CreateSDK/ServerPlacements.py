# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Placements.RotatedPillarKinetic')
_b1 = ModuleBinding('Content.Server.Placements.Shaft')
_b2 = ModuleBinding('Content.Server.Placements.ChutePlacement')
_b3 = ModuleBinding('Content.Server.Placements.Server')
_b4 = ModuleBinding('Content.Server.BlockStateApi')

ClutchPlacement = _b0.bind('ClutchPlacement')
EncasedChainDrivePlacement = _b0.bind('EncasedChainDrivePlacement')
ShaftPlacement = _b1.bind('ShaftPlacement')
ChutePlacement = _b2.bind('ChutePlacement')
PlacementRules = _b3.bind('PlacementRules')
getAuxFromBlockStates = _b4.bind('getAuxFromBlockStates')
