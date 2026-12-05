# -*- coding: utf-8 -*-
from ..QuModLibs.Systems.Loader.Client import LoaderSystem

from ..CreateSDK import Presence
from . import PulseGeneratorUi
from .Registrations import STEPS

Presence.attach(LoaderSystem.getSystem(), "client", STEPS)
