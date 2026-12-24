# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Redstone.AttachedPlacement')
_b1 = ModuleBinding('Content.Server.Interactions.RedstoneLinkInteraction')
_b2 = ModuleBinding('Content.Server.Helpers.SoundHelper')
_b3 = ModuleBinding('Content.Server.InteractionHandlers.CopperRoofInteractionHandler')
_b4 = ModuleBinding('Content.Server.Interactions.WrenchInteraction')
_b5 = ModuleBinding('Api.ServerApi.PlayerApi')
_b6 = ModuleBinding('Content.Server.CooldownManager')
_b7 = ModuleBinding('Content.Server.AimInput')
_b8 = ModuleBinding('Content.Server.UsePress')

breakIfUnsupported = _b0.bind('breakIfUnsupported')
_frequencyItem = _b1.bind('_frequencyItem')
playWorldSound = _b2.bind('playWorldSound')
playControllerPutSound = _b2.bind('playControllerPutSound')
playControllerTakeSound = _b2.bind('playControllerTakeSound')
isAxe = _b3.bind('isAxe')
_spend = _b3.bind('_spend')
_playWrenchRemoveSound = _b4.bind('_playWrenchRemoveSound')
_isCreativeMode = _b4.bind('_isCreativeMode')
giveItemToPlayer = _b5.bind('giveItemToPlayer')
checkCooldown = _b6.bind('checkCooldown')
isCrosshairAim = _b7.bind('isCrosshairAim')
acceptUse = _b8.bind('acceptUse')
