# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.Settings.ClientSettings')

isEnabled = _b0.bind('isEnabled')
inFxRange = _b0.bind('inFxRange')
