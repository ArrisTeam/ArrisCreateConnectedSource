# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.ValueBoxes.Transform')

opsToQuat = _b0.bind('opsToQuat')
textBoardEuler = _b0.bind('textBoardEuler')
