# -*- coding: utf-8 -*-

from collections import OrderedDict

from . import Copycats


def slabAssist(click):
    axis = click.states.get(Copycats.AXIS_STATE)
    target = click.beside(axis) if axis in Copycats.AXES else None
    if target is None:
        return None
    states = dict(click.states)
    if states.get(Copycats.SLAB_TYPE_STATE) == "double":
        states[Copycats.SLAB_TYPE_STATE] = "top" if click.hit[Copycats.AXES.index(axis)] > 0.5 else "bottom"
    return target, Copycats.SLAB, states


def beamAssist(click):
    axis = click.states.get(Copycats.AXIS_STATE)
    target = click.poleEnd(axis, lambda name, states: name == Copycats.BEAM and states.get(Copycats.AXIS_STATE) == axis
                           ) if axis in Copycats.AXES else None
    return (target, Copycats.BEAM, dict(click.states)) if target else None


def verticalStepAssist(click):
    target = click.poleEnd("y", lambda name, states: name == Copycats.VERTICAL_STEP)
    return (target, Copycats.VERTICAL_STEP, dict(click.states)) if target else None


ASSISTS = OrderedDict([(Copycats.SLAB, slabAssist), (Copycats.BEAM, beamAssist), (Copycats.VERTICAL_STEP, verticalStepAssist)])


def registerCopycatAssists(ctx):
    from ..CreateSDK.AssistRules import register as registerAssist
    from ..CreateSDK.GhostLooks import register as registerGhost

    if not registerAssist:
        return
    for shape, rule in ASSISTS.items():
        registerAssist(shape, (shape,), (shape,), rule, usesUp=True)
        registerGhost(shape, Copycats.appearanceStates(shape))
