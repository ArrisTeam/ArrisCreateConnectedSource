# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.SchematicSafeData')

SAFE_FIELDS_BY_BLOCK = _b0.bind('SAFE_FIELDS_BY_BLOCK')
