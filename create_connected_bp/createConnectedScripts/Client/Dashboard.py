# -*- coding: utf-8 -*-

from ..CreateSDK.ClientWorldAccess import ClientWorld
from ..CreateSDK.Ecs import System, registerSystem
from ..QuModLibs.Client import clientApi, levelId
from ..Shared import Dashboard
from ..Shared.DashboardEcs import lineFields, registerBlocks

compFactory = clientApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 530
_TRANSPARENT = (0.0, 0.0, 0.0, 0.0)
_components = {}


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

    def update(self, entity, comp):
        state = (comp.facing, tuple(_lines(comp)), comp.color, bool(comp.glowing))
        if state == self.shown:
            return
        self.shown = state
        facing, lines, color, glowing = state
        if facing not in Dashboard.OFFSETS:
            self.clear()
            return
        board = _textBoard()
        base = tuple(int(v) for v in entity.blockPos)
        rgba = Dashboard.textColor(color, glowing)
        rotation, scale = Dashboard.boardRotation(facing), Dashboard.boardScale()
        for index, text in enumerate(lines):
            boardId = self.ids[index]
            if not text:
                if boardId is not None:
                    board.RemoveTextBoard(boardId)
                    self.ids[index] = None
                continue
            center = Dashboard.lineCenter(facing, index)
            if boardId is None:
                boardId = board.CreateTextBoardInWorld(_str(text), rgba, _TRANSPARENT, False)
                if boardId is None:
                    continue
                self.ids[index] = boardId
                board.SetBoardDepthTest(boardId, True)
            board.SetText(boardId, _str(text))
            board.SetBoardTextColor(boardId, rgba)
            board.SetBoardRot(boardId, rotation)
            board.SetBoardScale(boardId, (scale, scale))
            board.SetBoardPos(boardId, tuple(base[i] + center[i] for i in range(3)))

    def clear(self):
        board = _textBoard()
        for index, boardId in enumerate(self.ids):
            if boardId is not None:
                board.RemoveTextBoard(boardId)
                self.ids[index] = None
        self.shown = None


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
        if self.tick % Dashboard.LAZY_TICK:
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
            hud.update()

        def _forget(self, entityId):
            boards = self._boards.pop(entityId, None)
            if boards is not None:
                boards.clear()


def registerDashboardClient(ctx):
    registerBlocks(ctx.ext)
    _registerSystem()
