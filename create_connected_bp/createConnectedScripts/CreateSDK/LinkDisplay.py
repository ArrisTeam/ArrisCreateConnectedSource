# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Redstone.ManualSources')
_b1 = ModuleBinding('Content.Client.WorkFrame')
_b2 = ModuleBinding('Content.Shared.WorkOrientation')
_b3 = ModuleBinding('Content.Shared.Redstone.LinkSlots')
_b4 = ModuleBinding('Content.Client.Systems.RedstoneLinkFrequencyDisplaySystem')
_b5 = ModuleBinding('Content.Client.Systems.AnalogLeverRenderSystem')

placardItemAngles = _b0.bind('placardItemAngles')
placardItemUp = _b0.bind('placardItemUp')
javaRotation = _b1.bind('javaRotation')
BLOCK_CENTER = _b1.bind('BLOCK_CENTER')
UPRIGHT = _b2.bind('UPRIGHT')
FLAT_ITEM_SIZE = _b3.bind('FLAT_ITEM_SIZE')
ITEM_SCALE = _b4.bind('ITEM_SCALE')
BLOCK_SCALE = _b4.bind('BLOCK_SCALE')
FLAT_PUSH = _b4.bind('FLAT_PUSH')
molangValues = _b5.bind('molangValues')
