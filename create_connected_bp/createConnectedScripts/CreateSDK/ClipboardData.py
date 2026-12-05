# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Clipboard.ClipboardData')
_b1 = ModuleBinding('Content.Shared.Clipboard.ClipboardItem')

lastViewedEntries = _b0.bind('lastViewedEntries')
readTag = _b1.bind('readTag')
