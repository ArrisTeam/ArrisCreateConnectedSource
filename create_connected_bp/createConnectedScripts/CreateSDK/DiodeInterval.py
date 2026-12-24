# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Redstone.DiodeInterval')

formatWorld = _b0.bind('formatWorld')
settingsToTicks = _b0.bind('settingsToTicks')
ticksToSettings = _b0.bind('ticksToSettings')
