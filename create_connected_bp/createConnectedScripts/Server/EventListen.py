# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Server import ListenForEvent

_registered = {}


def listenServerEvent(eventName, callback):
    module = (getattr(callback, "__module__", "") or "").split(".")[-1] or "anon"
    uniqueName = "%s__%s" % (module, callback.__name__)
    if uniqueName in _registered:
        diagnostic("duplicate server listener %s (%s, already on %s), ignored"
                   % (uniqueName, eventName, _registered[uniqueName]))
        return None
    _registered[uniqueName] = eventName

    def dispatch(*args):
        return callback(*args)

    dispatch.__name__ = uniqueName
    return ListenForEvent(eventName, None, dispatch)
