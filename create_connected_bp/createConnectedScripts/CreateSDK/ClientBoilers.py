# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.Systems.BoilerGaugeRenderSystem')

BoilerGaugeRenderSystem = _b0.bind('BoilerGaugeRenderSystem')
