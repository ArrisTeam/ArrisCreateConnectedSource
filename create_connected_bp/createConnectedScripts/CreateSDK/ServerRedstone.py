# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Redstone.RedstoneIO')
_b1 = ModuleBinding('Content.Server.Redstone.AttachedPlacement')
_b2 = ModuleBinding('Content.Server.BlockStateApi')
_b3 = ModuleBinding('Content.Server.Redstone.CircuitRebuild')
_b4 = ModuleBinding('Content.Server.Redstone.StoredPower')
_b5 = ModuleBinding('Content.Server.Redstone.ReceivedSignal')
_b6 = ModuleBinding('Content.Server.Redstone.StrengthEvents')

inputFrom = _b0.bind('inputFrom')
writeStates = _b0.bind('writeStates')
hasRigidFloor = _b1.bind('hasRigidFloor')
breakIfNoRigidFloor = _b1.bind('breakIfNoRigidFloor')
horizontalPlacementFacing = _b1.bind('horizontalPlacementFacing')
getBlockStates = _b2.bind('getBlockStates')
rebuild = _b3.bind('rebuild')
follow = _b4.bind('follow')
refresh = _b4.bind('refresh')
wouldReceive = _b5.bind('wouldReceive')
watch = _b6.bind('watch')
