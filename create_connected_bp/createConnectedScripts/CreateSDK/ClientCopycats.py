# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.UsePress')
_b1 = ModuleBinding('Content.Client.AimInput')
_b2 = ModuleBinding('Content.Shared.BoxRay')
_b3 = ModuleBinding('Content.Client.ContraptionSeatCamera')

current = _b0.bind('current')
isTapPick = _b1.bind('isTapPick')
clip = _b2.bind('clip')
clickReach = _b3.bind('clickReach')
reachOrigin = _b3.bind('reachOrigin')
reachSpan = _b3.bind('reachSpan')
