# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.InteractionHandlers.AlwaysPlaceItems')

addItemUseOverrideBlocks = _b0.bind('addItemUseOverrideBlocks')
