# -*- coding: utf-8 -*-

INVERTED_CLUTCH = "create_connected:inverted_clutch"
INVERTED_GEARSHIFT = "create_connected:inverted_gearshift"

BASE_BLOCKS = {
    INVERTED_CLUTCH: "create:clutch",
    INVERTED_GEARSHIFT: "create:gearshift",
}


def chargedFor(strength):
    return not (strength or 0) > 0


def chargeChange(oldStrength, newStrength):
    wasCharged, charged = chargedFor(oldStrength), chargedFor(newStrength)
    if wasCharged == charged:
        return None
    return charged, wasCharged


def registerBlocks(ext):
    from ..CreateSDK.Config import CreateBlockBehaviours, CreateBlockInitComponent

    for name, base in sorted(BASE_BLOCKS.items()):
        ext.registerBlock(
            name,
            components=list(CreateBlockInitComponent[base]),
            behaviours=list(CreateBlockBehaviours.get(base, ())),
        )
    ext.extendClutchBlocks(INVERTED_CLUTCH)
    ext.extendGearshiftBlocks(INVERTED_GEARSHIFT)
