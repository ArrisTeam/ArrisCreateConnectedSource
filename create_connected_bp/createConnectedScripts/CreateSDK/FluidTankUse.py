# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Interactions.ItemTankExchange')
_b1 = ModuleBinding('Content.Server.Interactions.BasinInteraction')
_b2 = ModuleBinding('Content.Server.Interactions.FluidTankInteraction')
_b3 = ModuleBinding('Content.Server.CooldownManager')

emptied = _b0.bind('emptied')
filled = _b0.bind('filled')
handItem = _b0.bind('handItem')
isCreative = _b0.bind('isCreative')
_replaceOrGiveItem = _b1.bind('_replaceOrGiveItem')
_playExchangeSound = _b2.bind('_playExchangeSound')
checkCooldown = _b3.bind('checkCooldown')
