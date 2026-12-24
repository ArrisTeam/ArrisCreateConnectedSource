# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.MultiBlockContainers')
_b1 = ModuleBinding('Content.Server.Helpers.BlockEntitySnapshot')
_b2 = ModuleBinding('Content.Server.Helpers.FluidTankMountedStorage')
_b3 = ModuleBinding('Content.Server.Helpers.ContraptionBlockRestore')

registerMultiBlockContainer = _b0.bind('registerMultiBlockContainer')
registerSnapshotRestore = _b1.bind('registerSnapshotRestore')
registerMountedFluidBlock = _b2.bind('registerMountedFluidBlock')
isRestoringContraptionBlock = _b3.bind('isRestoringContraptionBlock')
