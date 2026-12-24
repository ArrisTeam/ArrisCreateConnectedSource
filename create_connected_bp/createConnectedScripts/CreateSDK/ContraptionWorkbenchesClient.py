# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.Contraption.MountedInteractions')
_b1 = ModuleBinding('DolorScreens')

register = _b0.bind('register')
VANILLA_SCREENS = _b1.bind('VANILLA_SCREENS')
