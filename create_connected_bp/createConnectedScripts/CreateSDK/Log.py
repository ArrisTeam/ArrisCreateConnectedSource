# -*- coding: utf-8 -*-

from ._addon import ADDON_TAG

PREFIX = "[%s]" % ADDON_TAG


def _text(msg):
    try:
        if isinstance(msg, unicode):
            return msg.encode("utf-8")
    except NameError:
        pass
    return msg


def log(msg):
    pass


def diagnostic(msg):
    print("%s %s" % (PREFIX, _text(msg)))
