# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Components.FluidTankComponent')
_b1 = ModuleBinding('Content.Shared.Behaviours.FluidHandlerBehaviour')

FluidTankComponent = _b0.bind('FluidTankComponent')
FluidHandlerBehaviour = _b1.bind('FluidHandlerBehaviour')
