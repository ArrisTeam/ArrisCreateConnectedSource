# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.InteractionHandlers.ClientInteractionManager')
_b1 = ModuleBinding('Content.Client.Systems.GogglesOverlaySystem')

registerItemUseOnInterceptor = _b0.bind('registerItemUseOnInterceptor')
_isSneaking = _b0.bind('_isSneaking')
registerBlocks = _b0.bind('registerBlocks')
GogglesOverlaySystem = _b1.bind('GogglesOverlaySystem')
