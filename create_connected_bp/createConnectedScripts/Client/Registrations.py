# -*- coding: utf-8 -*-

STEPS = [
    ("inverted_transmissions", "Client.InvertedTransmissions:registerInvertedTransmissionsClient", None),
    ("gearboxes", "Client.Gearboxes:registerGearboxesClient", None),
    ("speed_clutches", "Client.SpeedClutches:registerSpeedClutchesClient", None),
    ("chain_cogwheel", "Client.ChainCogwheel:registerChainCogwheelClient", None),
    ("cross_connectors", "Client.CrossConnectors:registerCrossConnectorsClient", None),
    ("kinetic_battery", "Client.KineticBattery:registerKineticBatteryClient", None),
    ("gearshift_instructions", "Shared.GearshiftInstructions:registerGearshiftInstructions", None),
    ("brass_chute", "Client.BrassChute:registerBrassChuteClient", None),
    ("clutch_family", "Client.ClutchFamily:registerClutchFamilyClient", None),
    ("shear_pin", "Client.ShearPin:registerShearPinClient", None),
    ("kinetic_bridge", "Client.KineticBridge:registerKineticBridgeClient", None),
    ("crank_wheels", "Client.CrankWheel:registerCrankWheelsClient", None),
    ("inventory_ports", "Client.InventoryPorts:registerInventoryPortsClient", None),
    ("inventory_bridges", "Client.InventoryBridges:registerInventoryBridgesClient", None),
    ("dashboard", "Client.Dashboard:registerDashboardClient", None),
    ("item_silo", "Client.ItemSilo:registerItemSiloClient", None),
    ("pulse_generator", "Client.PulseGenerator:registerPulseGeneratorClient", None),
    ("linked_transmitters", "Client.LinkedTransmitters:registerLinkedTransmittersClient", None),
    ("fluid_vessel", "Client.FluidVessel:registerFluidVesselClient", None),
    ("copycats", "Client.Copycats:registerCopycatsClient", None),
]
