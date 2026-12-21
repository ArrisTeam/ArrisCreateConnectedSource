# -*- coding: utf-8 -*-

from ..ArrisKit.Server.SilkTouch import SilkTouchDrops
from .EventListen import listenServerEvent


def _isOwn(blockName):
    return blockName.startswith("create_connected:")


def registerSilkTouch(ctx):
    drops = SilkTouchDrops(_isOwn)
    listenServerEvent("ServerPlayerTryDestroyBlockEvent", drops.onTryDestroy)
    listenServerEvent("DestroyBlockEvent", drops.onDestroyed)
