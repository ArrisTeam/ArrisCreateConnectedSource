# -*- coding: utf-8 -*-

import traceback

from . import _addon, _host
from .Log import diagnostic, log
from .Steps import StepContext, StepResults, runSteps

_NOTICE_REPEAT = 3
_NOTICE_INTERVAL = 8.0

MODE_PENDING = "pending"
MODE_LINKED = "linked"
MODE_OUTDATED = "outdated"
MODE_STANDALONE = "standalone"


def _versionText(version):
    return ".".join(str(x) for x in version) if version else "未知"


class _Handshake(StepResults):

    def __init__(self, side):
        super(_Handshake, self).__init__(side)
        self.present = False
        self.ready = False
        self.ext = None
        self.apiVersion = 0
        self.apiTooOld = False
        self.hostTooOld = False

    def reset(self):
        self.__init__(self.side)


server = _Handshake("server")
client = _Handshake("client")


def of(side):
    return server if side == "server" else client


def isReady(side):
    return of(side).ready


def extension(side):
    return of(side).ext


def hasCapability(side, name):
    ext = of(side).ext
    return ext is not None and bool(ext.hasCapability(name))


class _Decision(object):

    def __init__(self):
        self.decided = False
        self.announced = None
        self.callbacks = []


_decisions = {"server": _Decision(), "client": _Decision()}


def mode(side):
    state = of(side)
    if state.ready:
        return MODE_LINKED
    if state.apiTooOld:
        return MODE_OUTDATED
    if _decisions[side].decided and not state.present:
        return MODE_STANDALONE
    return MODE_PENDING


def whenDecided(side, callback):
    decision = _decisions[side]
    decision.callbacks.append(callback)
    if decision.decided:
        _invoke(side, callback, mode(side))


def _invoke(side, callback, current):
    try:
        callback(current)
    except Exception as e:
        traceback.print_exc()
        diagnostic("%s: mode callback %r raised: %s" % (side, callback, e))


def _announce(side):
    decision = _decisions[side]
    current = mode(side)
    if current == decision.announced or current == MODE_PENDING:
        return
    if decision.announced is not None:
        diagnostic("%s: run mode changed from %s to %s after the decision" % (side, decision.announced, current))
    decision.announced = current
    for callback in list(decision.callbacks):
        _invoke(side, callback, current)


def _decide(side):
    decision = _decisions[side]
    if decision.decided:
        return
    decision.decided = True
    if not of(side).present:
        if _addon.REQUIRES_HOST:
            diagnostic("%s: main pack ready event not received; main pack NOT INSTALLED" % side)
        else:
            log("%s: main pack not present, running standalone" % side)
    _announce(side)


def _hostCapabilities(side, ext):
    if ext.hasCapability("capability_list"):
        return frozenset(ext.capabilities)
    events = _host.importCreateModule("Api.ExtensionApi._events")
    attr = "SERVER_CAPABILITIES" if side == "server" else "CLIENT_CAPABILITIES"
    return frozenset(getattr(events, attr, None) or ())


def handshake(side, ext, apiVersion, system, steps):
    state = of(side)
    if state.ready and state.ext is ext:
        log("%s: duplicate ready from the same main pack, steps not re-run" % side)
        return state
    state.reset()
    _host.forgetMissing()
    state.present = True
    state.apiVersion = int(apiVersion or 0)
    if ext.hasCapability("host_version"):
        state.hostVersion = tuple(ext.hostVersion)
    state.knownCapabilities = _hostCapabilities(side, ext)

    if state.apiVersion < _addon.API_VERSION:
        diagnostic("%s: main pack api v%d is older than v%d; nothing registered, update the main pack"
                   % (side, state.apiVersion, _addon.API_VERSION))
        state.hostTooOld = True
        state.apiTooOld = True
        if _decisions[side].decided:
            _announce(side)
        return state
    state.ext = ext
    if state.hostVersion is None or state.hostVersion < tuple(_addon.BUILT_AGAINST):
        state.hostTooOld = True
        diagnostic("%s: main pack %s is older than %s this addon is aligned with; steps using newer features will fail"
                   % (side, _versionText(state.hostVersion), _versionText(_addon.BUILT_AGAINST)))
    log("%s: main pack ready (host %s, api v%d)" % (side, _versionText(state.hostVersion), state.apiVersion))

    runSteps(side, steps, StepContext(side, ext, system, state))
    state.ready = True
    log("%s: %d step(s) done" % (side, len(steps)))

    failed = state.stepsWith("failed")
    skipped = state.stepsWith("skipped")
    if failed or skipped:
        diagnostic("%s: %d step(s) failed %s, %d skipped %s" % (side, len(failed), failed, len(skipped), skipped))
    if _decisions[side].decided:
        _announce(side)
    return state


class _ReadyListener(object):
    def __init__(self, side, system, steps):
        self.side = side
        self.system = system
        self.steps = steps

    def onReady(self, args):
        handshake(self.side, args["extension"], args.get("apiVersion", 0), self.system, self.steps)


def _alreadyReady(side):
    module = _host.importCreateModule("Api.ExtensionApi")
    if module is None:
        return None
    try:
        facade = module.getExtensionApi(side)
        if facade.isFrozen():
            return facade, getattr(module, "EXTENSION_API_VERSION", 0)
    except Exception as e:
        diagnostic("%s: could not query main pack state: %s" % (side, e))
    return None


def attach(system, side, steps):
    listener = _ReadyListener(side, system, steps)
    system.ListenForEvent(_host.EVENT_NAMESPACE, _host.EVENT_SYSTEM, _host.READY_EVENTS[side],
                          listener, listener.onReady)
    if side == "client":
        _watchScriptsLoaded(system, "client")
        _watchPlayerLoad(system)
    else:
        _watchScriptsLoaded(system, "server")
    found = _alreadyReady(side)
    if found is not None:
        log("%s: main pack already ready (hot reload), handshaking now" % side)
        handshake(side, found[0], found[1], system, steps)
        _decide(side)
    elif side == "server" and _serverAlreadyRunning():
        _decide("server")


def _serverAlreadyRunning():
    import mod.server.extraServerApi as serverApi

    try:
        return bool(serverApi.GetPlayerList())
    except Exception:
        return False


class _ScriptsLoadedWatcher(object):
    def __init__(self, side):
        self.side = side

    def onScriptsLoaded(self, args):
        if self.side == "server":
            import mod.server.extraServerApi as engineApi
        else:
            import mod.client.extraClientApi as engineApi
        engineApi.GetEngineCompFactory().CreateGame(engineApi.GetLevelId()).AddTimer(0.0, _decide, self.side)


def _watchScriptsLoaded(system, side):
    if side == "server":
        import mod.server.extraServerApi as engineApi

        eventName = "LoadServerAddonScriptsAfter"
    else:
        import mod.client.extraClientApi as engineApi

        eventName = "LoadClientAddonScriptsAfter"
    watcher = _ScriptsLoadedWatcher(side)
    system.ListenForEvent(engineApi.GetEngineNamespace(), engineApi.GetEngineSystemName(),
                          eventName, watcher, watcher.onScriptsLoaded)


def _noticeText():
    if not client.present:
        if not _addon.REQUIRES_HOST:
            return ""
        return "§c[%s] §f缺少前置模组 §e棱花Arris-机械动力§f，依赖它的内容不会工作，请一并安装。" % _addon.ADDON_NAME
    if client.hostTooOld:
        return "§c[%s] §f前置模组 §e棱花Arris-机械动力§f 版本过旧（需要 v%s 以上），部分内容不会工作，请更新。" % (
            _addon.ADDON_NAME, _versionText(_addon.BUILT_AGAINST))
    return ""


class _PlayerLoadWatcher(object):
    def __init__(self, system):
        self.system = system
        self.shown = 0

    def onPlayerLoaded(self, args):
        _decide("client")
        if _noticeText():
            self.notify()

    def notify(self):
        text = _noticeText()
        if not text:
            return
        import mod.client.extraClientApi as clientApi

        factory = clientApi.GetEngineCompFactory()
        levelId = clientApi.GetLevelId()
        factory.CreateTextNotifyClient(levelId).SetLeftCornerNotify(text)
        self.shown += 1
        if self.shown < _NOTICE_REPEAT:
            factory.CreateGame(levelId).AddTimer(_NOTICE_INTERVAL, self.notify)


def _watchPlayerLoad(system):
    import mod.client.extraClientApi as clientApi

    watcher = _PlayerLoadWatcher(system)
    system.ListenForEvent(clientApi.GetEngineNamespace(), clientApi.GetEngineSystemName(),
                          "OnLocalPlayerStopLoading", watcher, watcher.onPlayerLoaded)
