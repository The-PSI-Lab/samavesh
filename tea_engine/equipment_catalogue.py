"""Specification prompts for externally sized equipment. No design values are assumed."""

SPECIFICATIONS = {
    "Pump": "Rated flow and differential head, or vacuum suction duty",
    "Heat exchanger": "Heat-transfer area, duty and side-specific conditions",
    "Vessel": "Shell dimensions, empty weight and design pressure",
    "Reactor": "Reactor configuration, working volume and design conditions",
    "Compressor": "Consumed power, suction conditions and compression ratio",
    "Distillation column": "Shell size, design pressure and tray or packing details",
    "Valve": "Valve type, nominal diameter and pressure class",
    "Knockout drum": "Shell dimensions, empty weight and separator internals",
    "Dryer": "Dryer configuration, heat-transfer area or evaporation rate",
    "Adsorber": "Bed geometry, adsorbent and operating conditions",
    "Absorber": "Shell dimensions and tray or packing details",
    "Blower": "Consumed power and absolute discharge-to-suction pressure ratio",
    "Fan": "Actual inlet flow and total discharge head",
    "Thickener": "Settling area and basin construction",
    "Clarifier": "Settling area and basin construction",
    "Filter": "Filter type, active area and construction",
    "Centrifuge": "Bowl diameter or rated solids throughput",
    "Mill": "Mill type and rated feed throughput with ton convention",
}
