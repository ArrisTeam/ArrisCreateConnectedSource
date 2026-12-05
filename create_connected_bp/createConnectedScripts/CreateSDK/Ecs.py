# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Component')
_b1 = ModuleBinding('Content.Shared.Field')
_b2 = ModuleBinding('Content.Shared.System')
_b3 = ModuleBinding('Content.Shared.Behaviour')
_b4 = ModuleBinding('Content.Shared.World')

Component = _b0.bind('Component')
Field = _b1.bind('Field')
System = _b2.bind('System')
Behaviour = _b3.bind('Behaviour')
World = _b4.bind('World')
registerSystem = _b4.bind('registerSystem')
