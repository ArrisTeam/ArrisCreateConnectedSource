# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.ConnectionForwarding')

forwardedEnds = _b0.bind('forwardedEnds')
register = _b0.bind('register')
