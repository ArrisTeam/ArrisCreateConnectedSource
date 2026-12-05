# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Config')

CreateBlockInitComponent = _b0.bind('CreateBlockInitComponent')
CreateBlockBehaviours = _b0.bind('CreateBlockBehaviours')
