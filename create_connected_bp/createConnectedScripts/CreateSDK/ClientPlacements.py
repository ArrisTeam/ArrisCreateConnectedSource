# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Client.Placements.RotatedPillarKinetic')
_b1 = ModuleBinding('Content.Client.Placements.SixFaceMechanica')

ClutchPlacement = _b0.bind('ClutchPlacement')
EncasedCogwheelPlacement = _b0.bind('EncasedCogwheelPlacement')
ShaftPlacement = _b0.bind('ShaftPlacement')
CreativeMotorPlacement = _b1.bind('CreativeMotorPlacement')
