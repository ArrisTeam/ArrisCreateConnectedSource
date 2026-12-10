# -*- coding: utf-8 -*-

TYPES = ("TURN_AWAIT", "TURN_TIME", "LOOP")

TEXTS = {
    "gui.sequenced_gearshift.instruction.turn_await": "维持",
    "gui.sequenced_gearshift.instruction.turn_await.descriptive": "旋转直到新的红石脉冲",
    "gui.sequenced_gearshift.instruction.turn_time": "时间",
    "gui.sequenced_gearshift.instruction.turn_time.descriptive": "旋转指定时间",
    "gui.sequenced_gearshift.instruction.turn_time.duration": "持续时间",
    "gui.sequenced_gearshift.instruction.loop": "循环",
    "gui.sequenced_gearshift.instruction.loop.descriptive": "重新启动整个序列",
}


def registerGearshiftInstructions(ctx):
    from ..CreateSDK.GearshiftInstructions import enableInstructionType

    for instructionType in TYPES:
        enableInstructionType(instructionType, TEXTS)
