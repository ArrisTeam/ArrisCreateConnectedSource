# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Redstone.LinkNetwork')

registerWildcard = _b0.bind('registerWildcard')
