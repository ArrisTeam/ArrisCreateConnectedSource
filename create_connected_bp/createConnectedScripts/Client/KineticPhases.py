# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import System, registerSystem
from ..QuModLibs.Client import clientApi, levelId

compFactory = clientApi.GetEngineCompFactory()

SYSTEM_PRIORITY = 2
_WATCHED = frozenset(("SixFacingComponent", "ThreeFacingComponent", "TwoFacingComponent"))
_phases = {}
_state = {"registered": False}


def register(blockName, phases):
    _phases[blockName] = phases
    if not _state["registered"]:
        _state["registered"] = True
        _registerSystem()


def _apply(entity):
    phases = _phases.get(entity.blockName)
    if phases is None or entity.context.get("externalTransformRequired"):
        return True
    values = phases(entity)
    if values is None:
        return False
    pos = tuple(entity.blockPos)
    blockInfo = compFactory.CreateBlockInfo(levelId)
    for name, value in values:
        blockInfo.SetBlockEntityMolangValue(pos, name, float(value))
    return True


def _registerSystem():
    @registerSystem("ClientWorld", priority=SYSTEM_PRIORITY)
    class CreateConnectedKineticPhaseSystem(System):
        requiredComponents = ["RPMComponent"]

        def __init__(self, world):
            super(CreateConnectedKineticPhaseSystem, self).__init__(world)
            self._pending = {}

        def onEntityAdded(self, entity):
            super(CreateConnectedKineticPhaseSystem, self).onEntityAdded(entity)
            if not _apply(entity):
                self._pending[entity.id] = entity

        def onEntityRemoved(self, entity):
            super(CreateConnectedKineticPhaseSystem, self).onEntityRemoved(entity)
            self._pending.pop(entity.id, None)

        def update(self, dt=0):
            if self._pending:
                for entityId, entity in list(self._pending.items()):
                    if _apply(entity):
                        del self._pending[entityId]
            for entityId in self._world._syncDirtyEntityIds:
                if entityId not in self._matchedEntityIds:
                    continue
                entity = self._world.getEntity(entityId)
                if entity is not None and entity.blockName in _phases and entity.isSyncDirty(_WATCHED) \
                        and _apply(entity):
                    self._pending.pop(entityId, None)
