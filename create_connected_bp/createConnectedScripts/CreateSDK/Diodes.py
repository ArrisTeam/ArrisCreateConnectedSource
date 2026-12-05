# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Behaviours.DiodeWrenchBehaviour')
_b1 = ModuleBinding('Content.Shared.Redstone.DiodeLogic')

DiodeWrenchBehaviour = _b0.bind('DiodeWrenchBehaviour')
shapeOutput = _b1.bind('shapeOutput')
