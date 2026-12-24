# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.ContraptionInteractions')
_b1 = ModuleBinding('Content.Server.Interactions.VanillaScreens')

currentCenter = _b0.bind('currentCenter')
openVanillaScreen = _b1.bind('openVanillaScreen')
