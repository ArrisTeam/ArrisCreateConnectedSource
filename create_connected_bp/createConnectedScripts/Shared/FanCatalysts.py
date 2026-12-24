# -*- coding: utf-8 -*-

EMPTY_FAN_CATALYST = "create_connected:empty_fan_catalyst"

PROCESSING_TYPES = {
    "create_connected:fan_blasting_catalyst": "blasting",
    "create_connected:fan_smoking_catalyst": "smoking",
    "create_connected:fan_splashing_catalyst": "splashing",
    "create_connected:fan_haunting_catalyst": "haunting",
}

ENRICHED_FAN_CATALYST = "create_connected:fan_enriched_catalyst"
ENRICHED = "createnuclear:enriched"
ENRICHED_RECIPE = "create_connected:item_application/enriched_catalyst_from_empty"

ALL_CATALYSTS = (EMPTY_FAN_CATALYST,) + tuple(sorted(PROCESSING_TYPES)) + (ENRICHED_FAN_CATALYST,)
