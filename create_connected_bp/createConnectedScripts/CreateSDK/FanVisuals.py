# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.Effects.AirFlowEffect')

PROCESSING_COLOR_CONFIG = _b0.bind('PROCESSING_COLOR_CONFIG')
