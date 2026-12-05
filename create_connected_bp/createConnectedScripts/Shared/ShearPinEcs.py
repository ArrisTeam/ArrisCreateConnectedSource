# -*- coding: utf-8 -*-

from ..CreateSDK.Ecs import Component
from .ShearPin import SHEAR_PIN


class CreateConnectedShearPinComponent(Component):
    pass


def registerBlocks(ext):
    from ..CreateSDK.Config import CreateBlockBehaviours, CreateBlockInitComponent

    ext.registerComponent(CreateConnectedShearPinComponent)
    ext.registerBlock(SHEAR_PIN,
                      components=list(CreateBlockInitComponent["create:shaft"]) + [(CreateConnectedShearPinComponent,)],
                      behaviours=list(CreateBlockBehaviours.get("create:shaft", ())))
