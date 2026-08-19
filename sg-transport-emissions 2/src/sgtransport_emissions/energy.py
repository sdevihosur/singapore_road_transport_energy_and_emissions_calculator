"""
Energy-unit conversions for expressing road transport energy use the way
national energy statistics do: kilotonnes of oil equivalent (ktoe), the unit
EMA uses in the Singapore Energy Statistics, converted to terawatt-hours
(TWh) for an intuitive headline figure.

Two energy sources are combined:

1. Electricity (EVs): already known directly in kWh from the grid module.
2. Combustion fuel (petrol/diesel vehicles): we don't model litres of fuel
   consumed anywhere in this package, so instead of introducing a new,
   loosely-sourced litres-per-100km assumption, we back out the energy
   content from CO2 already emitted, using IPCC's own published
   CO2-per-unit-energy combustion factors. This keeps the whole chain
   traceable to two standard references (IPCC for combustion, IEA for the
   toe definition) rather than a third assumption stacked on top.

Reference constants:

- 1 tonne of oil equivalent (toe) = 41.868 GJ = 11.63 MWh (IEA standard
  definition -- https://www.iea.org/reports/unit-converter).
  => 1 ktoe = 41,868 GJ = 11,630 MWh = 11.63 GWh = 0.01163 TWh.
- IPCC 2006 Guidelines for National GHG Inventories, Vol. 2, Table 1.4,
  default CO2 emission factors on a net calorific value basis:
    Motor Gasoline: 69.3 kg CO2 / GJ
    Diesel Oil:     74.1 kg CO2 / GJ
  These let us convert "kg CO2 emitted from combustion" back into "GJ of
  fuel energy burned" without needing a separate fuel-economy assumption.
"""

from __future__ import annotations

#: 1 toe = 41.868 GJ (IEA standard)
GJ_PER_TOE = 41.868
GJ_PER_KTOE = GJ_PER_TOE * 1000  # 41,868 GJ per ktoe

#: 1 toe = 11.63 MWh -> 1 ktoe = 11,630 MWh = 11,630,000 kWh
KWH_PER_KTOE = 11_630_000

#: 1 ktoe = 0.01163 TWh
TWH_PER_KTOE = 0.01163

#: IPCC 2006 default CO2 combustion factors, kg CO2 per GJ (net calorific value)
COMBUSTION_KGCO2_PER_GJ: dict[str, float] = {
    "Petrol": 69.3,
    "Diesel": 74.1,
}

#: Which combustion factor applies to each fleet segment's dominant fuel.
#: "Cars & station wagons" and "Taxis" are treated as petrol-based even
#: though some are hybrids, since hybrids still burn petrol -- their CO2
#: factor is just lower per km due to efficiency, not a different fuel.
FLEET_SEGMENT_COMBUSTION_FUEL: dict[str, str] = {
    "Cars & station wagons": "Petrol",
    "Motorcycles & scooters": "Petrol",
    "Goods & other vehicles": "Diesel",
    "Buses": "Diesel",
    "Taxis": "Petrol",
}


def kg_co2_to_gj(kg_co2: float, fuel: str) -> float:
    """Back out combustion energy (GJ) from CO2 emitted, via an IPCC factor."""
    factor = COMBUSTION_KGCO2_PER_GJ.get(fuel)
    if factor is None:
        raise ValueError(f"No combustion factor for fuel {fuel!r}. Known: {list(COMBUSTION_KGCO2_PER_GJ)}")
    return kg_co2 / factor


def gj_to_ktoe(gj: float) -> float:
    return gj / GJ_PER_KTOE


def kwh_to_ktoe(kwh: float) -> float:
    return kwh / KWH_PER_KTOE


def ktoe_to_twh(ktoe: float) -> float:
    return ktoe * TWH_PER_KTOE
