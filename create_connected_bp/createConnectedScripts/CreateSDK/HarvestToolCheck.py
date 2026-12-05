# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.InteractionHandlers.HarvestToolHandler')

_isHarvestTool = _b0.bind('_isHarvestTool')
