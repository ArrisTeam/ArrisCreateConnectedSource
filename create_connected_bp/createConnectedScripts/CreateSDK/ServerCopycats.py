# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Copycat')
_b1 = ModuleBinding('Content.Server.Helpers.BlockFaces')
_b2 = ModuleBinding('Content.Server.Systems.Walls')

setShapeSneakWrench = _b0.bind('setShapeSneakWrench')
statesChanged = _b0.bind('statesChanged')
isFaceSturdy = _b1.bind('isFaceSturdy')
isConnectionException = _b1.bind('isConnectionException')
isWall = _b2.bind('isWall')
isFenceGate = _b2.bind('isFenceGate')
