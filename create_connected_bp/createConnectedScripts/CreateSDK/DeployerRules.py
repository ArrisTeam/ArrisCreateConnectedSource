# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.DeployerOwnPlacements')
_b1 = ModuleBinding('Content.Server.Helpers.SoundHelper')

registerRule = _b0.bind('registerRule')
registerBlockMaterial = _b1.bind('registerBlockMaterial')
