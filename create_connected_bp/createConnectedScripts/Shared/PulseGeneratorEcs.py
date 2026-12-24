# -*- coding: utf-8 -*-

from ..CreateSDK.Diodes import DiodeWrenchBehaviour
from ..CreateSDK.Ecs import Component, Field
from .PulseGenerator import BLOCK


class CreateConnectedSequencedPulseGeneratorComponent(Component):
    program = Field(default="", persistent=True)
    runtime = Field(default="", persistent=True)
    owner = Field(default="", persistent=True)


def registerBlocks(ext):
    ext.registerComponent(CreateConnectedSequencedPulseGeneratorComponent)
    ext.registerBlock(BLOCK, components=[(CreateConnectedSequencedPulseGeneratorComponent,)],
                      behaviours=[(DiodeWrenchBehaviour,)])
