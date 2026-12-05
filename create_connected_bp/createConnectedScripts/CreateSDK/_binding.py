# -*- coding: utf-8 -*-

from . import _host

MISSING = []


class MissingSymbolError(ImportError):
    pass


def _versionText(version):
    if not version:
        return "未知"
    return ".".join(str(x) for x in version)


def _describe(path, action):
    from . import Presence
    from ._addon import BUILT_AGAINST

    host = None
    for side in ("server", "client"):
        if Presence.of(side).hostVersion:
            host = Presence.of(side).hostVersion
            break
    return "主包缺少 %s，%s（附属包按主包 %s 对齐，当前主包 %s）" % (
        path, action, _versionText(BUILT_AGAINST), _versionText(host))


class _MissingMeta(type):
    def __new__(mcs, name, bases, namespace):
        for base in bases:
            if isinstance(base, _MissingMeta):
                raise MissingSymbolError(_describe(base._arrisPath, "不能继承它定义 %s" % name))
        return type.__new__(mcs, name, bases, namespace)

    def __call__(cls, *args, **kwargs):
        raise MissingSymbolError(_describe(cls._arrisPath, "不能调用"))

    def __getattr__(cls, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        raise MissingSymbolError(_describe(cls._arrisPath, "不能读取属性 %s" % name))

    def __nonzero__(cls):
        return False

    __bool__ = __nonzero__

    def __repr__(cls):
        return "<CreateSDK 缺失的主包符号 %s>" % cls._arrisPath


def missing(relativePath, name):
    path = "%s.%s" % (relativePath, name)
    MISSING.append(path)
    return _MissingMeta(str(name), (object,), {"_arrisPath": path, "__module__": __name__})


def isMissing(obj):
    return isinstance(obj, _MissingMeta)


def requireHost(moduleName):
    if not _host.hasCreateMod():
        raise ImportError(
            "%s imported before the main pack is ready; import it inside a registration step" % moduleName)


class ModuleBinding(object):

    def __init__(self, relativePath):
        self.relativePath = relativePath
        self._module = None

    def module(self):
        if self._module is None:
            self._module = _host.importCreateModule(self.relativePath)
        return self._module

    def bind(self, name):
        module = self.module()
        if module is not None and hasattr(module, name):
            return getattr(module, name)
        return missing(self.relativePath, name)

    def bindModule(self):
        module = self.module()
        if module is not None:
            return module
        parent, _, leaf = self.relativePath.rpartition(".")
        return missing(parent, leaf)
