# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Interactions.ClipboardSettingsInteraction')
_b1 = ModuleBinding('Content.Shared.Clipboard.ClipboardCloneables')

_FieldFilter = _b0.bind('_FieldFilter')
_Target = _b0.bind('_Target')
_pasteFiltering = _b0.bind('_pasteFiltering')
filterPayload = _b1.bind('filterPayload')
filteringWrite = _b1.bind('filteringWrite')
