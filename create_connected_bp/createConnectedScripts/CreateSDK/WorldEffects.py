# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.WorldCommand')
_b1 = ModuleBinding('Content.Server.Helpers.SoundHelper')

particleAt = _b0.bind('particleAt')
blockDestroyParticle = _b0.bind('blockDestroyParticle')
playBlockBreakSound = _b1.bind('playBlockBreakSound')
playBlockPlaceSound = _b1.bind('playBlockPlaceSound')
playValueSettingsFeedbackSound = _b1.bind('playValueSettingsFeedbackSound')
playInkSacUseSound = _b1.bind('playInkSacUseSound')
playDyeUseSound = _b1.bind('playDyeUseSound')
