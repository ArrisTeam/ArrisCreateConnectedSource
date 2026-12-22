# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Config.CopycatConstants')
_b1 = ModuleBinding('Content.Shared.CopycatRules')

addShape = _b0.bind('addShape')
limitNamespaceMaterials = _b1.bind('limitNamespaceMaterials')
