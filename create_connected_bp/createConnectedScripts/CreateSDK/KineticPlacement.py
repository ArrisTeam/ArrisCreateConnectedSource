# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Placements.DirectionalKinetic')
_b1 = ModuleBinding('Content.Server.Placements.PistonPlacement')
_b2 = ModuleBinding('Content.Server.BlockStateApi')
_b3 = ModuleBinding('Content.Shared.Base.Replaceable')
_b4 = ModuleBinding('Content.Shared.Base.PlacementRules')

DirectionalKineticPlacement = _b0.bind('DirectionalKineticPlacement')
_getPreferredFacing = _b0.bind('_getPreferredFacing')
facingToAux = _b0.bind('facingToAux')
invertAuxFacing = _b0.bind('invertAuxFacing')
isPlayerSneaking = _b0.bind('isPlayerSneaking')
DIRECTIONS = _b0.bind('DIRECTIONS')
_neighborHasShaftTowards = _b0.bind('_neighborHasShaftTowards')
_getNearestLookingDirection = _b1.bind('_getNearestLookingDirection')
getBlockStatesFromAux = _b2.bind('getBlockStatesFromAux')
VANILLA_REPLACEABLE_BLOCKS = _b3.bind('VANILLA_REPLACEABLE_BLOCKS')
canPlaceBlock = _b4.bind('canPlaceBlock')
