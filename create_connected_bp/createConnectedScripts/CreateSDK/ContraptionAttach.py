# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Contraption.MovementChecks')

registerFaceAttachedBlock = _b0.bind('registerFaceAttachedBlock')
