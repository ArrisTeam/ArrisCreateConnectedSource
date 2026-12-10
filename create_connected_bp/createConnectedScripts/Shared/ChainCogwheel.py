# -*- coding: utf-8 -*-

ENCASED_CHAIN_COGWHEEL = "create_connected:encased_chain_cogwheel"
BASE_BLOCK = "create:encased_chain_drive"
POSE_SOURCE = "create:andesite_encased_cogwheel"


def registerBlocks(ext):
    from ..CreateSDK.ChainDrives import addChainDrive
    from ..CreateSDK.Components import CogSize, CogwheelTypeComponent
    from ..CreateSDK.Config import CreateBlockBehaviours, CreateBlockInitComponent

    ext.registerBlock(ENCASED_CHAIN_COGWHEEL,
                      components=list(CreateBlockInitComponent[BASE_BLOCK]) + [(CogwheelTypeComponent, CogSize.SMALL)],
                      behaviours=list(CreateBlockBehaviours.get(BASE_BLOCK, ())))
    addChainDrive(ENCASED_CHAIN_COGWHEEL)
    if ext.hasCapability("contraption_palette_block_poses"):
        ext.contraptions.registerPaletteBlockPose(ENCASED_CHAIN_COGWHEEL, POSE_SOURCE)
