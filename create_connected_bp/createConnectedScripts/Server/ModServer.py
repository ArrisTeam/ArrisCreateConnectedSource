# -*- coding: utf-8 -*-
from ..QuModLibs.Systems.Loader.Server import LoaderSystem

from ..CreateSDK import Presence
from .Registrations import STEPS

try:
    from ..Debug.Steps import STEPS as DEBUG_STEPS
except ImportError:
    DEBUG_STEPS = []

Presence.attach(LoaderSystem.getSystem(), "server", STEPS + DEBUG_STEPS)
