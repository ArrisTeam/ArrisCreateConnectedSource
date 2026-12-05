# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.ItemDataSerializer')

serializeItemDict = _b0.bind('serializeItemDict')
deserializeItemDict = _b0.bind('deserializeItemDict')
