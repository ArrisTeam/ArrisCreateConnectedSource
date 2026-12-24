# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.Unobstructed')

isClear = _b0.bind('isClear')
isUnobstructed = _b0.bind('isUnobstructed')
