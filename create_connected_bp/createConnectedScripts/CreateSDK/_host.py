# -*- coding: utf-8 -*-

CREATE_SCRIPT_PACKAGE = "arrisCreateScripts"

EVENT_NAMESPACE = "arrisCreate"
EVENT_SYSTEM = "ExtensionApi"
READY_EVENTS = {
    "server": "ServerExtensionApiReady",
    "client": "ClientExtensionApiReady",
}

_MODULE_CACHE = {}


def _importFunctions():
    fns = []
    try:
        import mod.server.extraServerApi as serverApi

        fns.append(serverApi.ImportModule)
    except ImportError:
        pass
    try:
        import mod.client.extraClientApi as clientApi

        fns.append(clientApi.ImportModule)
    except ImportError:
        pass
    return fns


def importModule(path):
    if path in _MODULE_CACHE:
        return _MODULE_CACHE[path]
    module = None
    failures = []
    for fn in _importFunctions():
        try:
            module = fn(path)
        except Exception:
            import traceback

            failures.append(traceback.format_exc())
            module = None
        if module is not None:
            break
    if module is None and failures:
        from .Log import diagnostic

        diagnostic("ImportModule(%s) raised: main pack is present but failed to import\n%s" % (path, "".join(failures)))
    _MODULE_CACHE[path] = module
    return module


def importCreateModule(relativePath):
    return importModule("%s.%s" % (CREATE_SCRIPT_PACKAGE, relativePath))


def hasCreateMod():
    return importCreateModule("Api.ExtensionApi") is not None


def forgetMissing():
    for path in [p for p, m in _MODULE_CACHE.items() if m is None]:
        del _MODULE_CACHE[path]
