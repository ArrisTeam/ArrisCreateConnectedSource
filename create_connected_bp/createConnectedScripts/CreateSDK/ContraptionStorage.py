# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.MultiBlockContainers')
_b1 = ModuleBinding('Content.Server.Helpers.BlockEntitySnapshot')

registerMultiBlockContainer = _b0.bind('registerMultiBlockContainer')
registerSnapshotRestore = _b1.bind('registerSnapshotRestore')
