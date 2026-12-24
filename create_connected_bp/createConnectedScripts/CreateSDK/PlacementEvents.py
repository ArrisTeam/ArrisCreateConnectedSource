# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.EventRegistry')
_b1 = ModuleBinding('Content.Server.PlacementHelpers.PlacementHelperRegistry')

registerHandler = _b0.bind('registerHandler')
HELPER_PLACED_EVENT = _b1.bind('HELPER_PLACED_EVENT')
ASKING_KEY = _b1.bind('ASKING_KEY')
