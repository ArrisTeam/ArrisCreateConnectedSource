# -*- coding: utf-8 -*-

STEPS = [
    ("inverted_transmissions", "Server.InvertedTransmissions:registerInvertedTransmissions", None),
    ("clutch_family", "Server.ClutchFamily:registerClutchFamily", None),
    ("shear_pin", "Server.ShearPin:registerShearPin", None),
    ("kinetic_bridge", "Server.KineticBridge:registerKineticBridge", None),
    ("crank_wheels", "Server.CrankWheel:registerCrankWheels", None),
    ("inventory_ports", "Server.InventoryPorts:registerInventoryPorts", "funnel_containers"),
    ("inventory_bridges", "Server.InventoryBridges:registerInventoryBridges", "funnel_containers"),
    ("dashboard", "Server.Dashboard:registerDashboard", None),
    ("item_silo", "Server.ItemSilo:registerItemSilo", "funnel_containers"),
    ("pulse_generator", "Server.PulseGenerator:registerPulseGenerator", "redstone_signals"),
    ("linked_transmitters", "Server.LinkedTransmitters:registerLinkedTransmitters", "redstone_links"),
    ("fluid_vessel", "Server.FluidVessel:registerFluidVessel", None),
    ("fan_catalysts", "Server.FanCatalysts:registerFanCatalysts", "fan_builtin_catalysts"),
    ("harvest_tools", "Server.HarvestTools:registerHarvestTools", None),
    ("redstone_consumers", "Server.RedstoneConsumers:registerRedstoneConsumers", "redstone_signals"),
]
