# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Fluids.FluidContainerRegistry')

FluidContainerRegistry = _b0.bind('FluidContainerRegistry')
