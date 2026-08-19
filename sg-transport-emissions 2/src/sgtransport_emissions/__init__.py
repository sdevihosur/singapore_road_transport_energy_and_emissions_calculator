"""sgtransport_emissions: CO2e calculator for Singapore road transport."""

from .calculator import (
    AnnualResult,
    Calculator,
    ElectricityDemandResult,
    FleetEstimate,
    NationalEnergyEstimate,
    TripResult,
    UnknownVehicleFuelError,
)
from .energy import (
    COMBUSTION_KGCO2_PER_GJ,
    GJ_PER_KTOE,
    KWH_PER_KTOE,
    TWH_PER_KTOE,
    gj_to_ktoe,
    kg_co2_to_gj,
    ktoe_to_twh,
    kwh_to_ktoe,
)
from .factors import (
    DEFAULT_FACTORS_GCO2_PER_KM,
    VEHICLE_CLASSES,
    all_vehicle_names,
    valid_fuels_for,
)
from .fleet_data import (
    CAR_FUEL_TREND,
    FLEET_2025,
    latest_ev_car_population,
    total_fleet_2025,
)
from .grid import (
    DEFAULT_GRID_SOURCES,
    EV_ENERGY_KWH_PER_KM,
    FUEL_MIX_2024_PCT,
    GEF_OM_KGCO2_PER_KWH,
    GRID_DECARBONISATION_OUTLOOK,
    LATEST_GEF_KGCO2_PER_KWH,
    LATEST_GEF_YEAR,
    GridAssumptions,
    GridSource,
    blended_gef,
    ev_factor_gco2_per_km,
)

__version__ = "0.5.0"

__all__ = [
    "CAR_FUEL_TREND",
    "COMBUSTION_KGCO2_PER_GJ",
    "DEFAULT_FACTORS_GCO2_PER_KM",
    "DEFAULT_GRID_SOURCES",
    "EV_ENERGY_KWH_PER_KM",
    "FLEET_2025",
    "FUEL_MIX_2024_PCT",
    "GEF_OM_KGCO2_PER_KWH",
    "GJ_PER_KTOE",
    "GRID_DECARBONISATION_OUTLOOK",
    "KWH_PER_KTOE",
    "LATEST_GEF_KGCO2_PER_KWH",
    "LATEST_GEF_YEAR",
    "TWH_PER_KTOE",
    "VEHICLE_CLASSES",
    "AnnualResult",
    "Calculator",
    "ElectricityDemandResult",
    "FleetEstimate",
    "GridAssumptions",
    "GridSource",
    "NationalEnergyEstimate",
    "TripResult",
    "UnknownVehicleFuelError",
    "__version__",
    "all_vehicle_names",
    "blended_gef",
    "ev_factor_gco2_per_km",
    "gj_to_ktoe",
    "kg_co2_to_gj",
    "ktoe_to_twh",
    "kwh_to_ktoe",
    "latest_ev_car_population",
    "total_fleet_2025",
    "valid_fuels_for",
]
