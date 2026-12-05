# -*- coding: utf-8 -*-

from .CrankWheel import COG_SIZES, WHEELS


def _named(entry):
    return getattr(entry[0], "__name__", entry[0])


def registerBlocks(ext):
    from ..CreateSDK.Config import CreateBlockBehaviours, CreateBlockInitComponent

    crank = [entry for entry in CreateBlockInitComponent["create:hand_crank"] if _named(entry) != "ParticleEffectComponent"]
    for name, size in sorted(COG_SIZES.items()):
        ext.registerBlock(name, components=crank + [("ParticleEffectComponent", 0.75, 0.65), ("CogwheelTypeComponent", size)],
                          behaviours=list(CreateBlockBehaviours.get("create:hand_crank", ())))


def registerPaletteBlockPoses(ctx):
    if ctx.hasCapability("contraption_palette_block_poses"):
        ctx.ext.contraptions.registerPaletteBlockPose(sorted(WHEELS), "create:creative_motor")
