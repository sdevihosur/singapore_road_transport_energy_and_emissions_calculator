"""
Emission factor reference data.

Defaults are illustrative, derived from published methodology conventions
(not an official NEA/LTA emissions inventory):

- Petrol combustion:  ~2.31 kg CO2 / litre  (IPCC / GHG Protocol Tier 1)
- Diesel combustion:  ~2.68 kg CO2 / litre  (IPCC / GHG Protocol Tier 1)
- Singapore grid factor: ~0.40 kg CO2 / kWh (natural-gas-dominant grid),
  used to derive a well-to-wheel factor for electric vehicles.

All factors are expressed as grams of CO2-equivalent per vehicle-kilometre
(gCO2e/km) so they can be applied directly to a distance. Override any of
these at runtime -- see `Calculator(factors=...)`.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VehicleClass:
    """A vehicle type paired with an available set of fuel/powertrain options."""

    name: str
    fuels: tuple[str, ...]


VEHICLE_CLASSES: tuple[VehicleClass, ...] = (
    VehicleClass("Car", ("Petrol", "Diesel", "Hybrid", "Plug-in Hybrid", "Electric")),
    VehicleClass("Motorcycle", ("Petrol", "Electric")),
    VehicleClass("Taxi", ("Petrol", "Hybrid")),
    VehicleClass("Bus", ("Diesel", "Electric")),
    VehicleClass("Goods vehicle", ("Diesel (light)", "Diesel (heavy)")),
)

#: gCO2e per vehicle-km, keyed as "<Vehicle> — <Fuel>". Electric vehicle
#: keys ("Car — Electric", "Motorcycle — Electric", "Bus — Electric") are
#: intentionally absent here -- they're derived at runtime from the grid
#: emission factor, see `calculator.GRID_DERIVED_KEYS` and `grid.py`.
DEFAULT_FACTORS_GCO2_PER_KM: dict[str, float] = {
    "Car — Petrol": 165,
    "Car — Diesel": 175,
    "Car — Hybrid": 100,
    "Car — Plug-in Hybrid": 60,
    "Motorcycle — Petrol": 85,
    "Taxi — Petrol": 170,
    "Taxi — Hybrid": 105,
    "Bus — Diesel": 950,
    "Goods vehicle — Diesel (light)": 260,
    "Goods vehicle — Diesel (heavy)": 820,
}

#: Fuel-combustion factors, kg CO2 per litre (IPCC/GHG Protocol Tier 1 defaults)
FUEL_COMBUSTION_KGCO2_PER_LITRE: dict[str, float] = {
    "Petrol": 2.31,
    "Diesel": 2.68,
}

#: Singapore grid emission factor, kg CO2 per kWh (illustrative; update from
#: the latest EMA/NEA published grid emission factor for production use)
GRID_FACTOR_KGCO2_PER_KWH: float = 0.40


def factor_key(vehicle: str, fuel: str) -> str:
    """Build the lookup key used in DEFAULT_FACTORS_GCO2_PER_KM."""
    return f"{vehicle} — {fuel}"


def valid_fuels_for(vehicle: str) -> tuple[str, ...]:
    for vc in VEHICLE_CLASSES:
        if vc.name == vehicle:
            return vc.fuels
    raise ValueError(f"Unknown vehicle class: {vehicle!r}")


def all_vehicle_names() -> list[str]:
    return [vc.name for vc in VEHICLE_CLASSES]
