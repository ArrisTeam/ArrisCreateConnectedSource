# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..Shared.ClipboardSettings import FILTER_KEYS, KEYS


def registerClipboardSettingsClient(ctx):
    for blockName, key in sorted(list(KEYS.items()) + list(FILTER_KEYS.items())):
        result = ctx.ext.clipboard.registerSettings(blockName, (key,))
        if not (result or {}).get("ok"):
            diagnostic("clipboard settings not registered: %s %s" % (blockName, (result or {}).get("error")))
