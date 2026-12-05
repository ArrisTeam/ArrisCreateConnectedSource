# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.FilterSlotInteraction')

applyFilterSlot = _b0.bind('applyFilterSlot')
