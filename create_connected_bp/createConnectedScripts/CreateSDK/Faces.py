# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Shared.Redstone.Faces')

targetDirection = _b0.bind('targetDirection')
directedWrench = _b0.bind('directedWrench')
neighbor = _b0.bind('neighbor')
opposite = _b0.bind('opposite')
sidedSlotCenter = _b0.bind('sidedSlotCenter')
diodeInputFace = _b0.bind('diodeInputFace')
diodeOutputFace = _b0.bind('diodeOutputFace')
latchSideFaces = _b0.bind('latchSideFaces')
faceAttachedTurn = _b0.bind('faceAttachedTurn')
