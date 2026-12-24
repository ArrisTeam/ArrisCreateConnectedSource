# -*- coding: utf-8 -*-

from ..CreateSDK.BuildPermission import mayBuild
from ..CreateSDK.ClipboardFilters import _FieldFilter, _Target, _pasteFiltering, filterPayload, filteringWrite
from ..CreateSDK.Ecs import Behaviour
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerKinetics import ServerWorld
from ..QuModLibs.Server import serverApi
from ..Shared import InventoryPorts
from ..Shared.ClipboardSettings import FILTERING
from ..Shared.InventoryPortsEcs import CreateConnectedBridgeNegativeFilter, CreateConnectedBridgePositiveFilter


class CreateConnectedBridgeClipboardFilter(_FieldFilter):

    def __init__(self):
        super(CreateConnectedBridgeClipboardFilter, self).__init__(InventoryPorts.BRIDGE_COMPONENT)

    @staticmethod
    def slotOf(target):
        comp = target.component(InventoryPorts.BRIDGE_COMPONENT)
        if comp is None or comp.axis not in InventoryPorts.AXES or not 0 <= target.face < 6:
            return None
        ends, face = InventoryPorts.axisEnds(comp.axis), InventoryPorts.FACE_NAMES[target.face]
        if face not in ends:
            return None
        return Behaviour.getFromEntity(target.entity, CreateConnectedBridgeNegativeFilter if face == ends[0]
                                       else CreateConnectedBridgePositiveFilter)

    def current(self, target):
        slot = self.slotOf(target)
        return (slot.filterItem or "", int(slot.filterAux or 0), slot.filterCustomData or "") if slot is not None else ("", 0, "")

    def stack(self, target):
        slot = self.slotOf(target)
        return (slot.filterStack or "") if slot is not None else ""

    def apply(self, target, itemName, aux, data):
        slot = self.slotOf(target)
        if slot is None:
            return True
        slot.filterItem = itemName
        slot.filterAux = aux if itemName else 0
        slot.filterCustomData = data if itemName else ""
        slot.filterStack = ""
        slot._syncDeployerDisplayMirror()
        ServerWorld().persistEntity(target.entity, onlyDirty=True)
        return True


_FILTER = CreateConnectedBridgeClipboardFilter()


def _targetOf(ctx):
    if ctx.get("entityId") is not None:
        return None
    target = _Target(ctx["playerId"], ctx["pos"], ctx["dimensionId"], ctx["blockName"], ctx["face"])
    return target if target.entity is not None and target.entity.blockName == ctx["blockName"] else None


def copyFilter(ctx):
    target = _targetOf(ctx)
    if target is None:
        return None
    return {FILTERING: filteringWrite(False, 0, 0, 1, filterPayload(*_FILTER.current(target)))}


def pasteFilter(ctx, values):
    target = _targetOf(ctx)
    if target is None or not mayBuild(serverApi, ctx["playerId"]):
        return False
    return bool(_pasteFiltering(target, _FILTER, values[FILTERING]))


def registerClipboardFilters(ctx):
    result = ctx.ext.clipboard.registerSettings(InventoryPorts.BRIDGE, (FILTERING,), copyFilter, pasteFilter)
    if not (result or {}).get("ok"):
        diagnostic("clipboard filters not registered: %s" % (result or {}).get("error"))
