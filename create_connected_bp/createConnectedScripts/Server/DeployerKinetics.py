# -*- coding: utf-8 -*-

from ..CreateSDK.DeployerRules import registerBlockMaterial, registerRule
from ..Shared import (Brake, ChainCogwheel, CrankWheel, CrossConnectors, Gearboxes, InvertedTransmissions, KineticBattery, KineticBridge,
                      OverstressClutch, ShearPin, SpeedClutches)

BLOCKS = (
    Brake.BRAKE, OverstressClutch.OVERSTRESS_CLUTCH, InvertedTransmissions.INVERTED_CLUTCH, InvertedTransmissions.INVERTED_GEARSHIFT,
    ShearPin.SHEAR_PIN, ChainCogwheel.ENCASED_CHAIN_COGWHEEL, KineticBattery.KINETIC_BATTERY, KineticBridge.BRIDGE,
) + SpeedClutches.BLOCKS + CrossConnectors.BLOCKS + tuple(sorted(Gearboxes.BLOCKS)) + tuple(sorted(CrankWheel.WHEELS))


def registerDeployerKinetics(_ctx):
    for name in BLOCKS:
        registerRule(name)
    for name in CrankWheel.WHEELS:
        registerBlockMaterial(name, "wood")
