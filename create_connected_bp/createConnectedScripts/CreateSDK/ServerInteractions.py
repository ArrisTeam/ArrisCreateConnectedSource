# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.InteractionHandlers.ServerInteractionManager')
_b1 = ModuleBinding('Content.Server.InteractionHandlers.HandCrankInteractionHandler')
_b2 = ModuleBinding('Content.Server.Interactions.WrenchInteraction')

onBlock = _b0.bind('onBlock')
onMatch = _b0.bind('onMatch')
swingPlayerHand = _b0.bind('swingPlayerHand')
CONSUMED_NO_SWING = _b0.bind('CONSUMED_NO_SWING')
_broadcastFakeTryPlaceBlock = _b0.bind('_broadcastFakeTryPlaceBlock')
_handCrankInteraction = _b1.bind('_handCrankInteraction')
_handleWrenchRemove = _b2.bind('_handleWrenchRemove')
