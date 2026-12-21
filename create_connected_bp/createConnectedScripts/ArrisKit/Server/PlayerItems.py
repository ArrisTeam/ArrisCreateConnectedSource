# -*- coding: utf-8 -*-

import mod.server.extraServerApi as serverApi

try:
    from mod.server.component import itemCompServer
except ImportError:
    raise


def giveItemToPlayer(playerId, itemDict, dimensionId):
    _item = itemCompServer.item._item

    itemName = itemDict.get("newItemName", "minecraft:air")
    auxValue = itemDict.get("newAuxValue", 0)
    totalCount = itemDict.get("count", 1)
    userData = itemDict.get("userData", None)
    durability = itemDict.get("durability")

    if itemName == "minecraft:air" or totalCount <= 0:
        return

    maxStack = _item.get_item_max_size(itemDict) or 64

    availableSpace = 0
    for slot in range(36):
        slotItem = _item.get_item_in_inventory_with_slot(playerId, slot, 1)
        if not slotItem or slotItem.get("count", 0) <= 0:
            availableSpace += maxStack
        else:
            if (
                slotItem.get("newItemName") == itemName
                and slotItem.get("newAuxValue", 0) == auxValue
                and slotItem.get("userData", None) == userData
                and (not durability or slotItem.get("durability") == durability)
            ):
                availableSpace += max(0, maxStack - slotItem.get("count", 0))
        if availableSpace >= totalCount:
            break

    toAdd = min(totalCount, availableSpace)
    toDrop = totalCount - toAdd

    baseDict = {"newItemName": itemName, "newAuxValue": auxValue, "userData": userData}
    for key in ("enchantData", "modEnchantData", "extraId", "durability"):
        if itemDict.get(key):
            baseDict[key] = itemDict[key]
    remaining = toAdd
    while remaining > 0:
        batch = min(remaining, maxStack)
        baseDict["count"] = batch
        remaining -= batch
        if _item.spawn_item_with_dict(baseDict):
            _item.move_spawned_item_to_inventory(playerId, -1, 1)

    if toDrop > 0:
        playerPos = serverApi.server_entity_module.get_entity_foot_pos(playerId)
        if playerPos:
            px, py, pz = playerPos
            remaining = toDrop
            while remaining > 0:
                batch = min(remaining, maxStack)
                baseDict["count"] = batch
                remaining -= batch
                if _item.spawn_item_with_dict(baseDict):
                    _item.move_spawned_item_to_level(dimensionId, px, py, pz)
