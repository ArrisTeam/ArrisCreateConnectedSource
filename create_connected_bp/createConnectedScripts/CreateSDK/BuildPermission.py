# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.BuildPermission')

mayBuild = _b0.bind('mayBuild')
addShaftUseBlocks = _b0.bind('addShaftUseBlocks')
