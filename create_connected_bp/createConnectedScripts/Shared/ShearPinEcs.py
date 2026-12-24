# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Component, Field
from .ShearPin import POLE_BLOCKS, SHEAR_PIN


class CreateConnectedShearPinComponent(Component):
    owner = Field(default="", persistent=True)


def registerBlocks(ext):
    from ..CreateSDK.Config import CreateBlockBehaviours, CreateBlockInitComponent
    from ..CreateSDK.ShaftTargets import register as registerShaftTarget

    ext.registerComponent(CreateConnectedShearPinComponent)
    ext.registerBlock(SHEAR_PIN,
                      components=list(CreateBlockInitComponent["create:shaft"]) + [(CreateConnectedShearPinComponent,)],
                      behaviours=list(CreateBlockBehaviours.get("create:shaft", ())))
    registerShaftTarget(SHEAR_PIN, POLE_BLOCKS)
