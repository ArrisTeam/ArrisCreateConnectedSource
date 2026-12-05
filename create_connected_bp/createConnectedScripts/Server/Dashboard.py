# -*- coding: utf-8 -*-

from ..CreateSDK.ClipboardData import lastViewedEntries, readTag
from ..CreateSDK.DisplayText import textWidth
from ..CreateSDK.KineticPlacement import invertAuxFacing, isPlayerSneaking
from ..CreateSDK.Log import diagnostic
from ..CreateSDK.ServerInteractions import onBlock
from ..CreateSDK.ServerKinetics import ServerWorld
from ..CreateSDK.ServerPlacements import PlacementRules
from ..QuModLibs.Server import levelId, serverApi
from ..Shared import Dashboard
from ..Shared.DashboardEcs import lineFields, registerBlocks

compFactory = serverApi.GetEngineCompFactory()

WRENCH = "create:wrench"


def _unicode(text):
    if isinstance(text, bytes):
        return text.decode("utf-8", "replace")
    return text or u""


def _stored(text):
    text = _unicode(text)
    return text.encode("utf-8") if bytes is str else text


def _fit(text):
    return _stored(Dashboard.truncated(Dashboard.stripFormatting(_unicode(text)), textWidth))


def _comp(entity):
    return entity.getComponent(Dashboard.COMPONENT) if entity else None


def setLines(comp, lines, start=0):
    for index, text in enumerate(lines):
        if start + index >= Dashboard.LINES:
            break
        field = lineFields()[start + index]
        value = _fit(text)
        if getattr(comp, field) != value:
            setattr(comp, field, value)


def _syncFromBlock(entity):
    states = compFactory.CreateBlockState(levelId).GetBlockStates(tuple(entity.blockPos), entity.dimensionId) or {}
    comp = _comp(entity)
    facing = Dashboard.FACINGS.get(states.get("minecraft:cardinal_direction"), -1)
    if comp.facing != facing:
        comp.facing = facing
    opened = bool(states.get(Dashboard.OPEN_STATE, True))
    if comp.open != opened:
        comp.open = opened


def toggleOpen(entity, playerId):
    pos, dimensionId = tuple(entity.blockPos), entity.dimensionId
    stateComp = compFactory.CreateBlockState(levelId)
    states = dict(stateComp.GetBlockStates(pos, dimensionId) or {})
    opened = not bool(states.get(Dashboard.OPEN_STATE, True))
    states[Dashboard.OPEN_STATE] = opened
    stateComp.SetBlockStates(pos, states, dimensionId)
    _comp(entity).open = opened
    if playerId:
        compFactory.CreateGame(levelId).SetOneTipMessage(
            playerId, _stored(Dashboard.ACTIVATE_HUD if opened else Dashboard.DEACTIVATE_HUD))


def _clipboardLines(itemDict):
    out = []
    for entry in lastViewedEntries(readTag(itemDict)):
        out.extend(_unicode(entry.get("text", u"")).split(u"\n"))
    return out


def _onUse(ctx):
    if ctx.handItemName == WRENCH:
        return None
    comp = _comp(ServerWorld().getEntityByPos(tuple(int(v) for v in ctx.blockPos), ctx.dimensionId))
    if comp is None:
        return None
    if ctx.isEmpty:
        setLines(comp, [u""] * Dashboard.LINES)
        return True
    if ctx.sneaking:
        return None
    name, item = ctx.handItemName, ctx.handItem
    if name == Dashboard.CLIPBOARD:
        setLines(comp, _clipboardLines(item))
        return True
    if name == Dashboard.NAME_TAG:
        custom = compFactory.CreateItem(levelId).GetCustomName(item)
        if not custom:
            return None
        setLines(comp, [custom])
        return True
    color = Dashboard.dyeOf(name)
    if color is not None:
        if comp.color != color:
            comp.color = color
        return True
    if name in (Dashboard.GLOW_INK_SAC, Dashboard.INK_SAC):
        glowing = name == Dashboard.GLOW_INK_SAC
        if comp.glowing != glowing:
            comp.glowing = glowing
        return True
    return None


class CreateConnectedDashboardPlacement(PlacementRules):
    BLOCK_ID = Dashboard.DASHBOARD

    def onPlace(self, args):
        if isPlayerSneaking(args):
            args["auxData"] = invertAuxFacing(self.BLOCK_ID, args["auxData"])


def _registerDisplayTarget(ext):
    display = ext.display

    class CreateConnectedDashboardTarget(display.DisplayTarget):
        ID = Dashboard.DISPLAY_TARGET

        def provideStats(self, ctx):
            return display.DisplayTargetStats(Dashboard.TARGET_ROWS, Dashboard.TARGET_WIDTH, self)

        def acceptText(self, line, lines, ctx):
            comp = _comp(ctx.targetEntity())
            if comp is None:
                return
            accepted = []
            for index, text in enumerate(lines):
                if line + index >= Dashboard.LINES:
                    break
                if index == 0:
                    display.reserveLine(ctx, line)
                elif display.isLineReserved(ctx, line + index):
                    break
                accepted.append(text)
            setLines(comp, accepted, line)

    for result in (display.registerTarget(Dashboard.DISPLAY_TARGET, CreateConnectedDashboardTarget()),
                   display.attachTarget(Dashboard.DASHBOARD, Dashboard.DISPLAY_TARGET)):
        if not (result or {}).get("ok"):
            diagnostic("dashboard display target not registered: %s" % (result or {}).get("error"))


def _registerSystem():
    from ..CreateSDK.Ecs import System, registerSystem

    @registerSystem("ServerWorld", priority=530)
    class CreateConnectedDashboardSystem(System):
        requiredComponents = [Dashboard.COMPONENT]

        def onEntityAdded(self, entity):
            super(CreateConnectedDashboardSystem, self).onEntityAdded(entity)
            _syncFromBlock(entity)


def registerDashboard(ctx):
    registerBlocks(ctx.ext)
    _registerSystem()
    onBlock(Dashboard.DASHBOARD, cancelUI=True)(_onUse)
    if ctx.hasCapability("display_targets"):
        _registerDisplayTarget(ctx.ext)
