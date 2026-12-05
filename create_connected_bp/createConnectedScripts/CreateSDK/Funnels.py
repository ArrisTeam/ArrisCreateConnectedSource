# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.FunnelContainerRegistry')

FunnelContainerHandler = _b0.bind('FunnelContainerHandler')
FunnelContainerRegistry = _b0.bind('FunnelContainerRegistry')
