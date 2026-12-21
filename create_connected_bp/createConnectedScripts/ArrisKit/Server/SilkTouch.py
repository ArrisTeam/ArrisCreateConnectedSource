# -*- coding: utf-8 -*-

from ...QuModLibs.Server import DestroyEntity, System as GameSystem, levelId, serverApi

compFactory = serverApi.GetEngineCompFactory()
_enum = serverApi.GetMinecraftEnum()
_CARRIED = _enum.ItemPosType.CARRIED
_SILK_TOUCH = _enum.EnchantType.MiningSilkTouch


def hasSilkTouch(item):
    return any(int(entry[0]) == _SILK_TOUCH for entry in (item or {}).get("enchantData") or ())


class SilkTouchDrops(object):

    def __init__(self, isOwn, keeps=()):
        self._isOwn = isOwn
        self._keeps = frozenset(keeps)
        self._mining = {}

    def onTryDestroy(self, args):
        playerId, name = args.get("playerId"), args.get("fullName")
        self._mining.pop(playerId, None)
        if playerId and self._isOwn(name) \
                and hasSilkTouch(compFactory.CreateItem(playerId).GetPlayerItem(_CARRIED, 0, True)):
            self._mining[playerId] = _mined(args)

    def onDestroyed(self, args):
        mined = _mined(args)
        if self._mining.pop(args.get("playerId"), None) != mined:
            return
        name, pos, dimensionId = mined
        itemComp = compFactory.CreateItem(levelId)
        for entityId in args.get("dropEntityIds") or ():
            item = itemComp.GetDroppedItem(entityId, True)
            if not item or item.get("newItemName") != name:
                continue
            if name in self._keeps:
                if item.get("newAuxValue"):
                    _replace(entityId, dict(item, newAuxValue=0), dimensionId)
                return
            _replace(entityId, dict(item, count=item.get("count", 1) - 1), dimensionId)
            compFactory.CreateBlockInfo(levelId).SpawnResources(name, pos, args.get("auxData", 0), 1.0, 0, dimensionId)
            return


def _mined(args):
    return args.get("fullName"), (args["x"], args["y"], args["z"]), args.get("dimensionId", 0)


def _replace(entityId, item, dimensionId):
    at = compFactory.CreatePos(entityId).GetFootPos()
    DestroyEntity(entityId)
    if item["count"] > 0:
        GameSystem.CreateEngineItemEntity(item, dimensionId, at)
