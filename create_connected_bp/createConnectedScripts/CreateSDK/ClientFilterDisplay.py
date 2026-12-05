# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.Systems.DetectorFilterDisplaySystem')
_b1 = ModuleBinding('Content.Client.AtlasUv')
_b2 = ModuleBinding('Content.Client.DisplayDropRegistry')

displayTransform = _b0.bind('displayTransform')
isBlockItem = _b1.bind('isBlockItem')
registerDisplayDrop = _b2.bind('registerDisplayDrop')
unregisterDisplayDrop = _b2.bind('unregisterDisplayDrop')
