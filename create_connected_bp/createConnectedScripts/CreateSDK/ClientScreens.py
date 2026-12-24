# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.UiManager.uiScripts.DisplayLinkUi')
_b1 = ModuleBinding('Content.Client.UiManager.uiScripts.UiCursorPos')
_b2 = ModuleBinding('Content.Client.UiManager.EditTextFilter')
_b3 = ModuleBinding('Content.Client.InteractionHandlers.ClientInteractionManager')
_b4 = ModuleBinding('Content.Client.AimInput')

selectionTooltip = _b0.bind('selectionTooltip')
scrollTooltip = _b0.bind('scrollTooltip')
scrollPitch = _b0.bind('scrollPitch')
getInputMode = _b1.bind('getInputMode')
INPUT_MODE_TOUCH = _b1.bind('INPUT_MODE_TOUCH')
unfilterNumber = _b2.bind('unfilterNumber')
registerItemPass = _b3.bind('registerItemPass')
clickPick = _b4.bind('clickPick')
isTapPick = _b4.bind('isTapPick')
