# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Behaviours.IWrenchable')

IWrenchable = _b0.bind('IWrenchable')
WrenchResult = _b0.bind('WrenchResult')
