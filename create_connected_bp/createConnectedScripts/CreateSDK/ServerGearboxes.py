# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Placements.Gearbox')
_b1 = ModuleBinding('Content.Server.Placements.RotatedPillarKinetic')
_b2 = ModuleBinding('Content.Shared.Behaviours.GearboxWrenchBehaviour')
_b3 = ModuleBinding('Content.Shared.WrenchRotation')

_getPlayerHorizontalAxis = _b0.bind('_getPlayerHorizontalAxis')
_getPreferredHorizontalAxis = _b1.bind('_getPreferredHorizontalAxis')
GearboxWrenchBehaviour = _b2.bind('GearboxWrenchBehaviour')
_axisToPosDir = _b3.bind('_axisToPosDir')
_dirToAxis = _b3.bind('_dirToAxis')
_getClockWise = _b3.bind('_getClockWise')
addGearboxPair = _b3.bind('addGearboxPair')
