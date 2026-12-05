# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.PistonRemovalGuard')
_b1 = ModuleBinding('Content.Server.Helpers.SourceSnapshotGuard')

isGuardedRemoval = _b0.bind('isGuardedRemoval')
isSourceSnapshotLocked = _b1.bind('isSourceSnapshotLocked')
