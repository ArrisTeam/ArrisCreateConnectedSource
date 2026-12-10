# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Component
from .ShearPin import POLE_BLOCKS, SHEAR_PIN


class CreateConnectedShearPinComponent(Component):
    pass


def registerBlocks(ext):
    from ..CreateSDK.Config import CreateBlockBehaviours, CreateBlockInitComponent
    from ..CreateSDK.ShaftTargets import register as registerShaftTarget

    ext.registerComponent(CreateConnectedShearPinComponent)
    ext.registerBlock(SHEAR_PIN,
                      components=list(CreateBlockInitComponent["create:shaft"]) + [(CreateConnectedShearPinComponent,)],
                      behaviours=list(CreateBlockBehaviours.get("create:shaft", ())))
    registerShaftTarget(SHEAR_PIN, POLE_BLOCKS)
