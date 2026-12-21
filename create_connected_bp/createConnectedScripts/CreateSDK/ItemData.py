# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.ItemDataSerializer')
_b1 = ModuleBinding('Content.Shared.NativeItemData')

serializeItemDict = _b0.bind('serializeItemDict')
deserializeItemDict = _b0.bind('deserializeItemDict')
serializeItemList = _b0.bind('serializeItemList')
deserializeItemList = _b0.bind('deserializeItemList')
encode = _b1.bind('encode')
