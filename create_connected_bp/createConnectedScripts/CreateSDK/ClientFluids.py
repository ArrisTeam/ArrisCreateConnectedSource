# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.FluidTextureSlots')

registerRenderer = _b0.bind('registerRenderer')
generationChanged = _b0.bind('generationChanged')
