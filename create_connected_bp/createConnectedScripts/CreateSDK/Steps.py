# -*- coding: utf-8 -*-

import traceback

from . import _addon, _host
from ._binding import MissingSymbolError
from .Log import diagnostic, log

SCRIPT_ROOT = __name__.rsplit(".", 2)[0]


class StepResults(object):

    def __init__(self, side):
        self.side = side
        self.hostVersion = None
        self.knownCapabilities = frozenset()
        self.steps = {}

    def recordStep(self, name, status, outcome):
        self.steps[name] = {"status": status, "outcome": outcome}

    def stepsWith(self, status):
        return sorted(name for name, r in self.steps.items() if r["status"] == status)


class StepContext(object):

    def __init__(self, side, ext, system, state):
        self.side = side
        self.ext = ext
        self.system = system
        self.hostVersion = state.hostVersion
        self.state = state

    def hasCapability(self, name):
        return bool(self.ext.hasCapability(name))

    log = staticmethod(log)
    diagnostic = staticmethod(diagnostic)


def resolveTarget(target):
    if callable(target):
        return target
    modulePath, _, funcName = target.partition(":")
    if not funcName:
        raise ValueError("步骤目标应写成 '模块路径:函数名'，收到 %r" % (target,))
    return getattr(_importOwnModule("%s.%s" % (SCRIPT_ROOT, modulePath)), funcName)


def _importOwnModule(path):
    modules = traceback.sys.modules
    module = modules.get(path)
    if module is not None:
        return module
    importlib = modules.get("importlib")
    if importlib is not None:
        return importlib.import_module(path)
    for importFunction in _host._importFunctions():
        module = importFunction(path)
        if module is not None:
            return module
    raise ImportError("No module named %s" % path)


def _builtCapabilities(side):
    return _addon.SERVER_CAPABILITIES if side == "server" else _addon.CLIENT_CAPABILITIES


def runSteps(side, steps, ctx):
    state = ctx.state
    known = state.knownCapabilities or frozenset()
    built = _builtCapabilities(side)
    for name, target, requires in steps:
        if requires is not None:
            if requires not in built and requires not in known:
                diagnostic("%s: step '%s' requires unknown capability '%s' (typo?)" % (side, name, requires))
                state.recordStep(name, "failed", "unknown capability: " + requires)
                continue
            if not ctx.hasCapability(requires):
                diagnostic("%s: step '%s' skipped, main pack lacks capability '%s' (main pack too old)"
                           % (side, name, requires))
                state.recordStep(name, "skipped", "main pack lacks " + requires)
                continue
        try:
            outcome = resolveTarget(target)(ctx)
            state.recordStep(name, "ok", outcome)
        except MissingSymbolError as e:
            state.recordStep(name, "failed", "missing symbol: %s" % (e,))
            diagnostic("%s: step '%s' disabled: %s" % (side, name, e))
        except Exception as e:
            traceback.print_exc()
            state.recordStep(name, "failed", "exception: %s" % (e,))
            diagnostic("%s: step '%s' raised: %s" % (side, name, e))


def stepNames(steps):
    return [name for name, _target, _requires in steps]
