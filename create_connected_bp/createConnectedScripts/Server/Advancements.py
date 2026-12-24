# -*- coding: utf-8 -*-

from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerKinetics import ServerWorld
from ..QuModLibs.Server import serverApi
from ..Shared import AdvancementNodes, Brake, KineticBattery, OverstressClutch, PulseGenerator, ShearPin
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

API_MODULE = "dolorAdvancementsScripts.Api.Server"
API_SYSTEM = ("dolorAdvancements", "ExtensionApi")
API_READY = "ServerApiReady"
NAMESPACE = "create_connected:"
PLACING_LIMIT = 64
OWNED = {
    ShearPin.SHEAR_PIN: (ShearPin.COMPONENT, "shear_pin"),
    OverstressClutch.OVERSTRESS_CLUTCH: (OverstressClutch.COMPONENT, "overstress_clutch"),
    Brake.BRAKE: (Brake.COMPONENT, "overpowered_brake_0"),
    KineticBattery.KINETIC_BATTERY: (KineticBattery.COMPONENT, "kinetic_battery"),
    PulseGenerator.BLOCK: (PulseGenerator.COMPONENT, "pulse_generator_infinite_loop"),
}

_api = [None]
_onChange = []
_onItem = {}
_onPlace = {}
_askingKey = [None]
_placing = {}


class _Receiver(object):
    def onReady(self, args):
        _attach((args or {}).get("api"))


_receiver = _Receiver()


def registerAdvancements(_ctx):
    api = serverApi.ImportModule(API_MODULE)
    if api is not None:
        _attach(api)
        return
    from ..QuModLibs.Systems.Loader.Server import LoaderSystem
    LoaderSystem.getSystem().ListenForEvent(API_SYSTEM[0], API_SYSTEM[1], API_READY, _receiver, _receiver.onReady)


def _attach(api):
    if api is None or _api[0] is not None:
        return
    from ..CreateSDK.PlacementEvents import ASKING_KEY, HELPER_PLACED_EVENT, registerHandler

    _api[0] = api
    count = api.registerAdvancements([dict(node) for node in AdvancementNodes.NODES])
    if count != len(AdvancementNodes.NODES):
        diagnostic("advancements: registered %s of %d nodes" % (count, len(AdvancementNodes.NODES)))
    tables = {"item": _onItem, "placed": _onPlace}
    for key, trigger in sorted(AdvancementNodes.TRIGGERS.items()):
        if trigger[0] == "any":
            _onChange.append(key)
        for name in trigger[1:]:
            tables[trigger[0]].setdefault(name, []).append(key)
    listenServerEvent("InventoryItemChangedServerEvent", _onInventoryChanged)
    listenServerEvent("ServerEntityTryPlaceBlockEvent", _onPlacing)
    registerHandler("ServerPlaceBlockEntityEvent")(_onPlaced)
    if HELPER_PLACED_EVENT:
        registerHandler(HELPER_PLACED_EVENT)(_onHelperPlaced)
    _askingKey[0] = ASKING_KEY if ASKING_KEY else None


def attached():
    return _api[0] is not None


def _award(playerId, key):
    nodeId = NAMESPACE + key
    return bool(_api[0].isDone(playerId, nodeId) or _api[0].addProgress(playerId, nodeId))


def _isOnline(playerId):
    return playerId in (serverApi.GetPlayerList() or ())


def awardOwner(entity):
    if _api[0] is None:
        return
    componentName, key = OWNED[entity.blockName]
    comp = entity.getComponent(componentName)
    if not comp.owner or not _isOnline(comp.owner):
        return
    if compFactory.CreateDimension(comp.owner).GetEntityDimensionId() == entity.dimensionId and _award(comp.owner, key):
        comp.owner = ""


def recordPlacer(entity, playerId):
    if _api[0] is None or entity is None or entity.blockName not in OWNED:
        return
    componentName, key = OWNED[entity.blockName]
    if not _api[0].isDone(playerId, NAMESPACE + key):
        entity.getComponent(componentName).owner = playerId


def _onInventoryChanged(args):
    playerId, item = args.get("playerId"), args.get("newItemDict") or {}
    for key in _onChange + _onItem.get(item.get("newItemName"), []):
        _award(playerId, key)


def _onPlacing(args):
    if _askingKey[0] and args.get(_askingKey[0]):
        return
    name = args.get("fullName")
    if (name in OWNED or name in _onPlace) and _isOnline(args.get("entityId")):
        if len(_placing) >= PLACING_LIMIT:
            _placing.clear()
        _placing[((args["x"], args["y"], args["z"]), args["dimensionId"])] = args


def _onPlaced(args):
    pos, dimensionId = (args["posX"], args["posY"], args["posZ"]), args["dimension"]
    placing = _placing.pop((pos, dimensionId), None)
    if placing is not None and not placing.get("cancel"):
        _placedBy(placing["entityId"], args["blockName"], pos, dimensionId)


def _onHelperPlaced(args):
    if _isOnline(args.get("entityId")):
        _placedBy(args["entityId"], args["fullName"], (args["x"], args["y"], args["z"]), args["dimensionId"])


def _placedBy(playerId, blockName, pos, dimensionId):
    for key in _onPlace.get(blockName, ()):
        _award(playerId, key)
    recordPlacer(ServerWorld().getEntityByPos(pos, dimensionId), playerId)
