# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Behaviour, Component, Field
from ..CreateSDK.Wrench import IWrenchable, WrenchResult
from . import Gearboxes

_SIX_OFFSETS = ((0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0))


class CreateConnectedGearboxComponent(Component):
    flips = Field(default=Gearboxes.flipsToMask(Gearboxes.DEFAULT_FLIPS), synced=True)


class CreateConnectedGearboxWrench(Behaviour, IWrenchable):

    NEEDS_TICK = False

    def onWrenched(self, clickedFace, playerId, **kwargs):
        from ..Server.Gearboxes import onWrenched
        onWrenched(self._entity, clickedFace)
        return WrenchResult.HANDLED

    def onSneakWrenched(self, playerId, **kwargs):
        return WrenchResult.PASS_THROUGH


def _sixWayConnect(facings):
    from ..CreateSDK.KineticConnect import Connect

    builder = Connect()
    for facing in facings:
        builder = builder.facing(facing)
        for offset in _SIX_OFFSETS:
            builder = builder.addSimple(*offset)
        builder = builder.done()
    return builder.build()


def _withShafts(components, connect):
    out = []
    for entry in components:
        if entry[0].__name__ == "ShaftConnectComponent":
            entry = (entry[0], connect)
        out.append(entry)
    return out


def blockComponents(blockName):
    from ..CreateSDK.Config import CreateBlockInitComponent

    kind, vertical = Gearboxes.BLOCKS[blockName]
    base = list(CreateBlockInitComponent["create:gearbox_vertical" if vertical else "create:gearbox"])
    if kind == Gearboxes.KIND_SIX_WAY:
        base = _withShafts(base, _sixWayConnect((3, 5) if vertical else (0,)))
    return base + [(CreateConnectedGearboxComponent,)]


def registerBlocks(ext):
    ext.registerComponent(CreateConnectedGearboxComponent)
    for name in sorted(Gearboxes.BLOCKS):
        ext.registerBlock(name, components=blockComponents(name), behaviours=[(CreateConnectedGearboxWrench,)])


def jeAxisOf(entity):
    two = entity.getComponent("TwoFacingComponent")
    return Gearboxes.jeAxis(entity.blockName, two.axis if two is not None else None)
