# -*- coding: utf-8 -*-

BRAKE = "create_connected:brake"
COMPONENT = "CreateConnectedBrakeComponent"

ACTIVE_STRESS = 16384.0
SMOKE_INTERVAL = 7
SMOKE_PARTICLE = "create_connected:brake_smoke"
SMOKE_SETTING = "create_connected:brake_smoke"
OVERPOWERED_RPM = 8


def stressFor(powered):
    return ACTIVE_STRESS if powered else 0.0


def brakeComponents(clutchComponents):
    out = [entry for entry in clutchComponents if getattr(entry[0], "__name__", entry[0]) != "StressTransmitterComponent"]
    out.append(("StressConsumerComponent", 0.0))
    return out
