# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Redstone.FrequencyHolders')

server = _b0.bind('server')
client = _b0.bind('client')
