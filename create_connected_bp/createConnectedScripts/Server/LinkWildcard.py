# -*- coding: utf-8 -*-

from ..CreateSDK.LinkWildcards import registerWildcard

WILDCARD = "create_connected:redstone_link_wildcard"


def registerLinkWildcard(ctx):
    registerWildcard(WILDCARD)
