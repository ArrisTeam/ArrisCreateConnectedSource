# -*- coding: utf-8 -*-

from ..CreateSDK.ClientScreens import registerItemPass
from ..CreateSDK.ClientWorldAccess import ClientWorld
from ..CreateSDK.DisplayText import textWidth
from ..CreateSDK.Ecs import System, registerSystem
from ..CreateSDK.Log import diagnostic
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import Dashboard
from ..Shared.DashboardEcs import lineFields, registerBlocks

compFactory = clientApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 530
_TRANSPARENT = (0.0, 0.0, 0.0, 0.0)
_components = {}
_mounted = {}
_UNSEEN_TICKS = 10


def _textBoard():
    board = _components.get("board")
    if board is None:
        board = _components["board"] = compFactory.CreateTextBoard(levelId)
    return board


def _str(text):
    if bytes is str and not isinstance(text, bytes):
        return (text or u"").encode("utf-8")
    if bytes is not str and isinstance(text, bytes):
        return text.decode("utf-8", "replace")
    return text or ""


def _unicode(text):
    return text.decode("utf-8", "replace") if isinstance(text, bytes) else (text or u"")


def _lines(comp):
    return [_unicode(getattr(comp, field)) for field in lineFields()]


class _Boards(object):

    def __init__(self):
        self.ids = [None] * Dashboard.LINES
        self.shown = None
        self.unseen = 0

    def update(self, entity, comp):
        state = (comp.facing, tuple(_lines(comp)), comp.color, bool(comp.glowing))
        if state == self.shown:
            return
        self.shown = state
        facing, lines, color, glowing = state
        if facing not in Dashboard.OFFSETS:
            self.clear()
            return
        self.write(lines, Dashboard.textColor(color, glowing))
        base = tuple(int(v) for v in entity.blockPos)
        centers = [Dashboard.lineCenter(facing, index) for index in range(Dashboard.LINES)]
        self.place(Dashboard.boardRotation(facing), [tuple(base[i] + center[i] for i in range(3)) for center in centers])

    def write(self, lines, rgba):
        board, scale = _textBoard(), Dashboard.boardScale()
        for index, line in enumerate(lines):
            text, boardId = Dashboard.screenLine(line, textWidth), self.ids[index]
            if not text:
                if boardId is not None:
                    board.RemoveTextBoard(boardId)
                    self.ids[index] = None
                continue
            if boardId is None:
                boardId = board.CreateTextBoardInWorld(_str(text), rgba, _TRANSPARENT, False)
                if boardId is None:
                    continue
                self.ids[index] = boardId
                board.SetBoardDepthTest(boardId, True)
            board.SetText(boardId, _str(text))
            board.SetBoardTextColor(boardId, rgba)
            board.SetBoardScale(boardId, (scale, scale))

    def place(self, rotation, places):
        board = _textBoard()
        for boardId, pos in zip(self.ids, places):
            if boardId is not None:
                board.SetBoardRot(boardId, rotation)
                board.SetBoardPos(boardId, pos)

    def clear(self):
        board = _textBoard()
        for index, boardId in enumerate(self.ids):
            if boardId is not None:
                board.RemoveTextBoard(boardId)
                self.ids[index] = None
        self.shown = None


def _noEntities(_view):
    return None


def _drawMounted(view, frame):
    data, facing = view.data, Dashboard.FACINGS.get(view.states.get("minecraft:cardinal_direction"))
    if not data or facing is None:
        return
    key = (view.contraptionId, view.relPos)
    boards = _mounted.get(key)
    if boards is None:
        boards = _mounted[key] = _Boards()
        boards.write([_unicode(line) for line in data["lines"]], Dashboard.textColor(data["color"], data["glowing"]))
    boards.unseen = 0
    pose = (frame.center, frame.quat)
    if pose != boards.shown:
        boards.shown = pose
        boards.place(*Dashboard.mountedPose(facing, frame.quat, frame.center))


def _dropMounted(view):
    boards = _mounted.pop((view.contraptionId, view.relPos), None)
    if boards is not None:
        boards.clear()


def _dropUnseen():
    for key, boards in list(_mounted.items()):
        boards.unseen += 1
        if boards.unseen > _UNSEEN_TICKS:
            boards.clear()
            del _mounted[key]


def _statusAt(seat, dimensionId):
    world = ClientWorld()
    out = []
    for direction in Dashboard.HORIZONTAL_ORDER:
        entity = world.getEntityByPos(Dashboard.seatOf(seat, direction), dimensionId)
        comp = entity.getComponent(Dashboard.COMPONENT) if entity else None
        if comp is None or not comp.open or comp.facing != Dashboard.oppositeFacing(direction):
            continue
        status = Dashboard.statusLine(_lines(comp), comp.color)
        if status:
            out.append(status)
    return out


class _Hud(object):

    def __init__(self):
        self.tick = 0
        self.cycle = 0
        self.shown = None
        self.sentAt = 0

    def update(self):
        self.tick += 1
        if self.tick % Dashboard.LAZY_PERIOD:
            return
        status = self._status()
        if status:
            if status != self.shown or self.tick - self.sentAt >= Dashboard.RENEW_TICKS:
                compFactory.CreateGame(levelId).SetTipMessage(_str(status))
                self.shown, self.sentAt = status, self.tick
            self.cycle += Dashboard.LAZY_TICK
        elif self.shown is not None:
            compFactory.CreateGame(levelId).SetTipMessage("")
            self.shown = None

    def _status(self):
        playerId = clientApi.GetLocalPlayerId()
        if not compFactory.CreatePlayer(playerId).isRiding():
            return None
        foot = compFactory.CreatePos(playerId).GetFootPos()
        if not foot:
            return None
        dimensionId = compFactory.CreateGame(levelId).GetCurrentDimension()
        seat = tuple(int(v // 1) for v in foot)
        if sum((foot[i] - seat[i] - 0.5) ** 2 for i in range(3)) > Dashboard.SEAT_RANGE_SQ:
            return None
        statuses = _statusAt(seat, dimensionId)
        return statuses[Dashboard.cycleIndex(self.cycle, len(statuses))] if statuses else None


def _registerSystem():
    hud = _Hud()

    @registerSystem("ClientWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedDashboardDisplaySystem(System):
        requiredComponents = [Dashboard.COMPONENT]

        def __init__(self, world):
            super(CreateConnectedDashboardDisplaySystem, self).__init__(world)
            self._boards = {}

        def onEntityRemoved(self, entity):
            self._forget(entity.id)
            super(CreateConnectedDashboardDisplaySystem, self).onEntityRemoved(entity)

        def onEntitySilentRemoved(self, entity):
            self._forget(entity.id)
            super(CreateConnectedDashboardDisplaySystem, self).onEntitySilentRemoved(entity)

        def onDimensionChanged(self, toDimensionId):
            for boards in self._boards.values():
                boards.clear()
            self._boards.clear()

        def update(self, dt=0):
            for entity in list(self._matchedEntities):
                if entity.active and entity.blockPos is not None:
                    self._boards.setdefault(entity.id, _Boards()).update(
                        entity, entity.getComponent(Dashboard.COMPONENT))
            _dropUnseen()
            hud.update()

        def _forget(self, entityId):
            boards = self._boards.pop(entityId, None)
            if boards is not None:
                boards.clear()


def _passesToItem(itemName, sneaking, _hit):
    if itemName == Dashboard.WRENCH:
        return False
    return bool(sneaking) or not Dashboard.useLooksAt(itemName)


def registerDashboardClient(ctx):
    registerBlocks(ctx.ext)
    _registerSystem()
    registerItemPass(Dashboard.DASHBOARD, _passesToItem)
    if ctx.hasCapability("contraption_actor_visuals"):
        result = ctx.ext.contraptions.registerActorVisual(Dashboard.DASHBOARD, _noEntities, _drawMounted, None, _dropMounted)
        if not (result or {}).get("ok"):
            diagnostic("dashboard contraption text not registered: %s" % (result or {}).get("error"))
