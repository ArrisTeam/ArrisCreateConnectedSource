# -*- coding: utf-8 -*-

try:
    _TEXT_TYPE = unicode
except NameError:
    _TEXT_TYPE = str
try:
    _INT_TYPES = (int, long)
except NameError:
    _INT_TYPES = (int,)

_SCALARS = (float, bool, str, bytes, _TEXT_TYPE) + _INT_TYPES

UNFREEZABLE = object()
_MISSING = object()


def toNbtSafe(value):
    if isinstance(value, _TEXT_TYPE):
        return value.encode("utf-8")
    if isinstance(value, list):
        return [toNbtSafe(item) for item in value]
    if isinstance(value, tuple):
        return tuple(toNbtSafe(item) for item in value)
    if isinstance(value, dict):
        return {toNbtSafe(k): toNbtSafe(v) for k, v in value.items()}
    return value


def freezeForCompare(value):
    if value is None or isinstance(value, _SCALARS):
        return value
    if isinstance(value, (list, tuple)):
        out = []
        for item in value:
            frozenItem = freezeForCompare(item)
            if frozenItem is UNFREEZABLE:
                return UNFREEZABLE
            out.append(frozenItem)
        return ("__seq__",) + tuple(out)
    if isinstance(value, dict):
        out = []
        try:
            keys = sorted(value.keys())
        except TypeError:
            return UNFREEZABLE
        for key in keys:
            frozenItem = freezeForCompare(value[key])
            if frozenItem is UNFREEZABLE:
                return UNFREEZABLE
            out.append((key, frozenItem))
        return ("__map__",) + tuple(out)
    return UNFREEZABLE


def writeIfChanged(bed, cache, key, value):
    safe = toNbtSafe(value)
    frozen = freezeForCompare(safe)
    if frozen is not UNFREEZABLE and cache.get(key, _MISSING) == frozen:
        return False
    bed[key] = safe
    if frozen is UNFREEZABLE:
        cache.pop(key, None)
    else:
        cache[key] = frozen
    return True


def unwrap(value):
    if isinstance(value, dict) and "__type__" in value and "__value__" in value:
        if value["__type__"] == 1 and value["__value__"] == 2:
            return None
        return value["__value__"]
    return value


def unwrapDeep(value):
    if isinstance(value, dict):
        if "__type__" in value and "__value__" in value:
            if value["__type__"] == 1 and value["__value__"] == 2:
                return None
            return unwrapDeep(value["__value__"])
        result = {}
        for key, item in value.items():
            key = unwrap(key) if isinstance(key, dict) else key
            result[key] = unwrapDeep(item)
        return result
    if isinstance(value, list):
        return [unwrapDeep(item) for item in value]
    return value
