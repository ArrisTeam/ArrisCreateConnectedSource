# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Systems.FluidTankSystem')
_b1 = ModuleBinding('Content.Server.Systems.FluidTankConnectionSystem')
_b2 = ModuleBinding('Content.Server.Systems.FluidPropagateSystem')

fillBoiler = _b0.bind('fillBoiler')
tickBoiler = _b0.bind('tickBoiler')
boilerTickStates = _b0.bind('boilerTickStates')
applyBoilerAttachments = _b1.bind('applyBoilerAttachments')
countBoilerAttachmentsAt = _b1.bind('countBoilerAttachmentsAt')
isIrrelevantNeighborChange = _b2.bind('isIrrelevantNeighborChange')
