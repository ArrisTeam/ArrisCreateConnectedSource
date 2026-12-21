# -*- coding: utf-8 -*-

from ..CreateSDK.ContraptionStorage import registerSnapshotRestore
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.FluidTankUse import _replaceOrGiveItem, checkCooldown, handItem, isCreative
from ..CreateSDK.KineticPlacement import (VANILLA_REPLACEABLE_BLOCKS, _getNearestLookingDirection, _getPreferredFacing,
                                          isPlayerSneaking)
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.RemovalGuards import isSourceSnapshotLocked
from ..CreateSDK.ServerInteractions import onBlock, onMatch
from ..CreateSDK.ServerKinetics import KineticConnectSystem, ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules, getAuxFromBlockStates
from ..CreateSDK.ServerRedstone import getBlockStates
from ..CreateSDK.SplitShafts import server as splitShafts
from ..CreateSDK.WorldEffects import playBlockPlaceSound
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import KineticBattery
from ..Shared.KineticBatteryEcs import completeOf, facingOf, registerBlocks, registerValueBoxes
from .EventListen import listenServerEvent

compFactory = serverApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 5
PLACE_PRIORITY = -10
CHARGED_PLACEMENT_TICKS = 20
_FACE_OFFSETS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))
_chargedPlacements = {}
_unsaved = set()


def _signalAt(blockPos, dimensionId):
    return compFactory.CreateRedStone(levelId).GetStrength(blockPos, dimensionId) or 0


def placedAux(args, pos, dimensionId):
    preferred = _getPreferredFacing(pos, dimensionId, compFactory.CreateBlockInfo(levelId))
    facing = KineticBattery.placementFacing(
        KineticBattery.FACE_NAMES.index(preferred) if preferred in KineticBattery.FACE_NAMES else None,
        int(_getNearestLookingDirection(args)), isPlayerSneaking(args))
    return getAuxFromBlockStates(KineticBattery.KINETIC_BATTERY, {
        "minecraft:facing_direction": KineticBattery.FACE_NAMES[facing], "create:mode": "block",
        KineticBattery.POWERED_STATE: _signalAt(pos, dimensionId) > 0, KineticBattery.LEVEL_STATE: 0})


class CreateConnectedKineticBatteryPlacement(PlacementRules):
    BLOCK_ID = KineticBattery.KINETIC_BATTERY

    def onPlace(self, args):
        aux = placedAux(args, (args["x"], args["y"], args["z"]), args["dimensionId"])
        if aux is not None:
            args["auxData"] = aux


def _batteryAt(blockPos, dimensionId):
    entity = ServerWorld().getEntityByPos(tuple(blockPos), dimensionId)
    comp = entity.getComponent(KineticBattery.COMPONENT) if entity is not None else None
    return entity, comp


def _modifier(entity, face, sourceFace):
    comp = entity.getComponent(KineticBattery.COMPONENT)
    facing = facingOf(entity)
    if comp is None or facing < 0:
        return 1.0
    return KineticBattery.modifier(facing, completeOf(comp), face)


def _applyKinetics(entity, comp):
    complete = completeOf(comp)
    discharging = bool(comp.discharging)
    producer = entity.getComponent("StressProducerComponent")
    generated = KineticBattery.generatedSpeed(discharging, complete, int(comp.direction))
    capacity = KineticBattery.stressCapacity(discharging, complete)
    if producer is not None and (producer.generatedSpeed != generated or producer.baseStress != capacity):
        producer.generatedSpeed = generated
        producer.baseStress = capacity
        producer.reActivateSource = True
        ServerWorld().notify("generating:reactivate", entity.id)
    consumer = entity.getComponent("StressConsumerComponent")
    impact = KineticBattery.stressImpact(discharging, complete)
    if consumer is not None and consumer.baseStress != impact:
        consumer.baseStress = impact
        ServerWorld().notify("consumer:reactivate", entity.id)


def _save(entity, comp):
    _unsaved.discard(entity.id)
    comp._markDirty("charge")


def _flush(comp):
    entity = comp.entity
    if entity is not None and entity.id in _unsaved:
        _save(entity, comp)


def _writeStates(entity, comp, level=None, discharging=None):
    level = comp.level if level is None else level
    discharging = bool(comp.discharging) if discharging is None else discharging
    if level == comp.level and discharging == bool(comp.discharging):
        return
    kinetic = (discharging != bool(comp.discharging)
               or KineticBattery.stageComplete(discharging, level) != completeOf(comp))
    blockPos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    serverWorld = ServerWorld()
    kineticSystem = serverWorld.getSystem(KineticConnectSystem) if kinetic else None
    if kineticSystem:
        kineticSystem._detachKinetics(entity)
        kineticSystem.getPropagator().detachSource(entity)
    compFactory.CreateBlockState(levelId).SetBlockStates(
        blockPos, {KineticBattery.LEVEL_STATE: level, KineticBattery.POWERED_STATE: discharging}, dimensionId)
    comp.level = level
    comp.discharging = discharging
    _save(entity, comp)
    _applyKinetics(entity, comp)
    if kineticSystem:
        serverWorld.scheduleTick(blockPos, dimensionId, 1, _reattach)


def _reattach(blockPos, dimensionId):
    serverWorld = ServerWorld()
    entity = serverWorld.getEntityByPos(blockPos, dimensionId)
    kineticSystem = serverWorld.getSystem(KineticConnectSystem)
    if entity is not None and kineticSystem:
        kineticSystem.restartKinetics(entity)


def _updateLevel(entity, comp):
    comp.shownCharge = KineticBattery.chargeHours(comp.charge)
    _writeStates(entity, comp, level=KineticBattery.crudeLevel(comp.charge))


def setCharge(entity, charge):
    comp = entity.getComponent(KineticBattery.COMPONENT)
    comp.charge = max(0.0, min(KineticBattery.MAX_CHARGE, float(charge)))
    _save(entity, comp)
    _updateLevel(entity, comp)


def setDirection(blockPos, dimensionId, direction):
    entity, comp = _batteryAt(blockPos, dimensionId)
    if comp is None or comp.direction == direction:
        return False
    comp.direction = direction
    _applyKinetics(entity, comp)
    return True


def _tick(entity, ticks):
    comp = entity.getComponent(KineticBattery.COMPONENT)
    network = entity.getComponent("NetworkComponent")
    if comp is None or network is None:
        return
    if (ticks + hash(entity.id)) % KineticBattery.SYNC_TICKS == 0:
        comp.shownCharge = KineticBattery.chargeHours(comp.charge)
        comp.loaded = network.networkStress > 0
        _flush(comp)
    if network.getSpeed() == 0 or not network.hasNetwork():
        return
    producer = entity.getComponent("StressProducerComponent")
    generated = producer.generatedSpeed if producer is not None else 0.0
    charge = KineticBattery.tickCharge(comp.charge, bool(comp.discharging), network.theoreticalSpeed,
                                       network.networkStress, network.networkCapacity, generated)
    if charge == comp.charge:
        return
    comp._data["charge"] = charge
    _unsaved.add(entity.id)
    level = KineticBattery.crudeLevel(charge)
    if level != comp.level:
        _writeStates(entity, comp, level=level)


def _expireChargedPlacements():
    for key in list(_chargedPlacements):
        _chargedPlacements[key] -= 1
        if _chargedPlacements[key] <= 0:
            del _chargedPlacements[key]


def _registerSystem():
    @registerSystem("ServerWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedKineticBatterySystem(System):
        requiredComponents = [KineticBattery.COMPONENT, "NetworkComponent"]

        def __init__(self, world):
            super(CreateConnectedKineticBatterySystem, self).__init__(world)
            self._ticks = 0

        def onEntityAdded(self, entity):
            super(CreateConnectedKineticBatterySystem, self).onEntityAdded(entity)
            states = getBlockStates(entity.blockPos, entity.dimensionId) or {}
            comp = entity.getComponent(KineticBattery.COMPONENT)
            comp.level = int(states.get(KineticBattery.LEVEL_STATE, 0) or 0)
            comp.discharging = bool(states.get(KineticBattery.POWERED_STATE))
            ServerWorld().scheduleTick(tuple(entity.blockPos), entity.dimensionId, 1, _settle)

        def onEntityRemoved(self, entity):
            _unsaved.discard(entity.id)
            super(CreateConnectedKineticBatterySystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            if entity.id in _unsaved:
                _unsaved.discard(entity.id)
                self._world.persistEntity(entity, onlyDirty=True)
            super(CreateConnectedKineticBatterySystem, self).onEntitySilentRemoved(entity)

        def update(self, dt=0):
            self._ticks += 1
            if _chargedPlacements:
                _expireChargedPlacements()
            for entity in list(self._matchedEntities):
                if entity.active:
                    _tick(entity, self._ticks)


def _settle(blockPos, dimensionId):
    entity, comp = _batteryAt(blockPos, dimensionId)
    if comp is None:
        return
    if _chargedPlacements.pop((tuple(blockPos), dimensionId), None) is not None:
        setCharge(entity, KineticBattery.MAX_CHARGE)
    elif not isSourceSnapshotLocked(blockPos, dimensionId):
        _updateLevel(entity, comp)
    _applyKinetics(entity, comp)


def _onRestored(entity, _comp, _snapshot):
    ServerWorld().scheduleTick(tuple(entity.blockPos), entity.dimensionId, 1, _settle)


def _onStrengthChanged(args):
    if args.get("blockName", "") != KineticBattery.KINETIC_BATTERY:
        return
    powered = (args.get("newStrength") or 0) > 0
    if powered == ((args.get("oldStrength") or 0) > 0):
        return
    entity, comp = _batteryAt((args["posX"], args["posY"], args["posZ"]), args["dimensionId"])
    if comp is not None and bool(comp.discharging) != powered:
        _writeStates(entity, comp, discharging=powered)


def _onPlaced(args):
    if args.get("blockName", "") != KineticBattery.KINETIC_BATTERY:
        return
    blockPos, dimensionId = (args["posX"], args["posY"], args["posZ"]), args["dimension"]
    powered = _signalAt(blockPos, dimensionId) > 0
    entity, comp = _batteryAt(blockPos, dimensionId)
    if comp is not None:
        if bool(comp.discharging) != powered:
            _writeStates(entity, comp, discharging=powered)
        return
    states = compFactory.CreateBlockState(levelId).GetBlockStates(blockPos, dimensionId) or {}
    if bool(states.get(KineticBattery.POWERED_STATE)) != powered:
        compFactory.CreateBlockState(levelId).SetBlockStates(blockPos, {KineticBattery.POWERED_STATE: powered},
                                                             dimensionId)


def _useBattery(ctx):
    held = ctx.handItemName
    if ctx.sneaking or held not in (KineticBattery.KINETIC_BATTERY, KineticBattery.CHARGED_BATTERY):
        return None
    if isSourceSnapshotLocked(ctx.blockPos, ctx.dimensionId):
        return True
    entity, comp = _batteryAt(ctx.blockPos, ctx.dimensionId)
    if comp is None:
        return None
    result = KineticBattery.swap(bool(comp.discharging), int(comp.level), comp.charge, held, not ctx.deployer)
    if result is None:
        return None
    if not ctx.deployer and not checkCooldown(ctx.playerId, ctx.blockPos):
        return True
    charge, returned = result
    setCharge(entity, charge)
    item = {"newItemName": returned, "newAuxValue": 0, "count": 1}
    if ctx.deployer:
        if ctx.deployerConsume is not None:
            ctx.deployerConsume(1)
        if ctx.deployerGive is not None and not ctx.deployerGive(item):
            _drop(item, ctx.blockPos, ctx.dimensionId)
    elif not isCreative(ctx.playerId):
        stack = handItem(ctx.playerId, ctx.selectSlot) or {}
        _replaceOrGiveItem(ctx.playerId, ctx.selectSlot, stack.get("count", 1), held, item)
    return True


def _holdsChargedBattery(ctx):
    return ctx.handItemName == KineticBattery.CHARGED_BATTERY and not ctx.deployer


def _replaceable(name):
    return name in ("minecraft:air", "minecraft:water", "minecraft:flowing_water") or name in VANILLA_REPLACEABLE_BLOCKS


def _placeChargedBattery(ctx):
    if isSourceSnapshotLocked(ctx.blockPos, ctx.dimensionId):
        return True
    dimensionId, pos = ctx.dimensionId, tuple(ctx.blockPos)
    if not _replaceable(ctx.blockName):
        offset = _FACE_OFFSETS[ctx.clickedFace if 0 <= ctx.clickedFace <= 5 else 1]
        pos = (pos[0] + offset[0], pos[1] + offset[1], pos[2] + offset[2])
    blockInfo = compFactory.CreateBlockInfo(levelId)
    if not blockInfo.MayPlace(KineticBattery.KINETIC_BATTERY, pos, ctx.clickedFace, dimensionId):
        return None
    if not checkCooldown(ctx.playerId, pos):
        return True
    aux = placedAux({"entityId": ctx.playerId, "face": ctx.clickedFace}, pos, dimensionId)
    if aux is None:
        return None
    _chargedPlacements[(pos, dimensionId)] = CHARGED_PLACEMENT_TICKS
    if blockInfo.SetBlockNew(pos, {"name": KineticBattery.KINETIC_BATTERY, "aux": aux}, dimensionId=dimensionId) is False:
        _chargedPlacements.pop((pos, dimensionId), None)
        return True
    playBlockPlaceSound(pos, KineticBattery.KINETIC_BATTERY, dimensionId=dimensionId)
    if not isCreative(ctx.playerId):
        stack = handItem(ctx.playerId, ctx.selectSlot) or {}
        _replaceOrGiveItem(ctx.playerId, ctx.selectSlot, stack.get("count", 1), KineticBattery.CHARGED_BATTERY, None)
    return True


def _drop(item, blockPos, dimensionId):
    compFactory.CreateItem(levelId).SpawnItemToLevel(
        item, dimensionId, (blockPos[0] + 0.5, blockPos[1] + 0.5, blockPos[2] + 0.5))


def _armInsert(blockPos, dimensionId, itemDict, simulate):
    entity, comp = _batteryAt(blockPos, dimensionId)
    held = (itemDict or {}).get("newItemName", "")
    if comp is None or (itemDict or {}).get("count", 0) <= 0:
        return 0
    result = KineticBattery.swap(bool(comp.discharging), int(comp.level), comp.charge, held, False)
    if result is None:
        return 0
    if not simulate:
        charge, returned = result
        setCharge(entity, charge)
        _drop({"newItemName": returned, "newAuxValue": 0, "count": 1}, blockPos, dimensionId)
    return 1


def _registerArmPoint(ext):
    class CreateConnectedKineticBatteryArmPoint(ext.RuntimePoint):
        def insert(self, blockPos, dimId, itemDict, simulate=False):
            return _armInsert(tuple(blockPos), dimId, itemDict, simulate)

    result = ext.registerArmPoint(KineticBattery.KINETIC_BATTERY, "deposit_only",
                                  CreateConnectedKineticBatteryArmPoint())
    if not (result or {}).get("ok"):
        diagnostic("kinetic battery arm point not registered: %s" % (result or {}).get("error"))


def _thresholdTarget(blockPos, dimensionId):
    _, comp = _batteryAt(blockPos, dimensionId)
    if comp is None:
        return None
    return int(KineticBattery.chargeHours(comp.charge)), 0, int(KineticBattery.CAPACITY_SU_HOURS)


def _registerDisplaySource(ext):
    display = ext.display

    class CreateConnectedKineticBatterySource(display.PercentOrProgressBarDisplaySource):
        ID = KineticBattery.DISPLAY_SOURCE

        def getName(self):
            return u"电池能量"

        def allowsLabeling(self, ctx):
            return True

        def getProgress(self, ctx):
            entity = ctx.sourceEntity()
            comp = entity.getComponent(KineticBattery.COMPONENT) if entity is not None else None
            return None if comp is None else comp.charge / KineticBattery.MAX_CHARGE

        def progressBarActive(self, ctx):
            return ctx.configInt("Mode") == KineticBattery.MODE_BAR

        def formatNumeric(self, ctx, level):
            if ctx.configInt("Mode") == KineticBattery.MODE_PERCENT:
                return display.PercentOrProgressBarDisplaySource.formatNumeric(self, ctx, level)
            text = KineticBattery.displayNumber(level, ctx.targetId() == "create:display_board")
            return text.decode("utf-8") if isinstance(text, bytes) else text

        def configFields(self, ctx, isFirstLine):
            if isFirstLine:
                return display.PercentOrProgressBarDisplaySource.configFields(self, ctx, isFirstLine)
            return [display.selectField(0, 120, "Mode", [u"数字", u"百分比", u"进度条"], title=u"显示格式")]

    for result in (display.registerSource(KineticBattery.DISPLAY_SOURCE, CreateConnectedKineticBatterySource()),
                   display.attachSource(KineticBattery.KINETIC_BATTERY, KineticBattery.DISPLAY_SOURCE)):
        if not (result or {}).get("ok"):
            diagnostic("kinetic battery display source not registered: %s" % (result or {}).get("error"))


def registerKineticBattery(ctx):
    _unsaved.clear()
    registerBlocks(ctx.ext)
    registerValueBoxes(ctx.ext)
    splitShafts.register(KineticBattery.KINETIC_BATTERY, _modifier)
    registerSnapshotRestore(KineticBattery.COMPONENT, _onRestored)
    _registerSystem()
    listenServerEvent("BlockStrengthChangedServerEvent", _onStrengthChanged)
    listenServerEvent("ServerPlaceBlockEntityEvent", _onPlaced)
    onBlock(KineticBattery.KINETIC_BATTERY, deployerUsable=True)(_useBattery)
    onMatch(_holdsChargedBattery, priority=PLACE_PRIORITY, itemName=KineticBattery.CHARGED_BATTERY)(_placeChargedBattery)
    if ctx.hasCapability("snapshot_flush"):
        ctx.ext.registerSnapshotFlush(KineticBattery.COMPONENT, _flush)
    if ctx.hasCapability("threshold_targets"):
        ctx.ext.redstone.registerThresholdTarget(KineticBattery.KINETIC_BATTERY, _thresholdTarget, unit=KineticBattery.UNIT)
    if ctx.hasCapability("display_sources"):
        _registerDisplaySource(ctx.ext)
    if ctx.hasCapability("arm_points"):
        _registerArmPoint(ctx.ext)
