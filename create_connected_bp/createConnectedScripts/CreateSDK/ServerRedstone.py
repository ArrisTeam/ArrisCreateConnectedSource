# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Redstone.RedstoneIO')
_b1 = ModuleBinding('Content.Server.Redstone.AttachedPlacement')
_b2 = ModuleBinding('Content.Server.BlockStateApi')

inputFrom = _b0.bind('inputFrom')
writeStates = _b0.bind('writeStates')
hasRigidFloor = _b1.bind('hasRigidFloor')
breakIfNoRigidFloor = _b1.bind('breakIfNoRigidFloor')
horizontalPlacementFacing = _b1.bind('horizontalPlacementFacing')
getBlockStates = _b2.bind('getBlockStates')
