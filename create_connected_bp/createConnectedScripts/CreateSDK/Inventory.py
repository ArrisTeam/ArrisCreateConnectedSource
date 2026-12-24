# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Api.ServerApi.InventoryApi')
_b1 = ModuleBinding('Content.Server.Helpers.ChunkParkingHooks')
_b2 = ModuleBinding('Content.Server.Helpers.HopperIOHelper')

isContainer = _b0.bind('isContainer')
getContainerSize = _b0.bind('getContainerSize')
getAllSlots = _b0.bind('getAllSlots')
extractFromSlot = _b0.bind('extractFromSlot')
insertItem = _b0.bind('insertItem')
getMaxStackSize = _b0.bind('getMaxStackSize')
simulateInsertAll = _b0.bind('simulateInsertAll')
afterNativeWrite = _b1.bind('afterNativeWrite')
HopperIOHelper = _b2.bind('HopperIOHelper')
