"""
Reference fleet data sourced from LTA Annual Vehicle Statistics 2025.
https://www.lta.gov.sg/content/ltagov/en/who_we_are/statistics_and_publications/statistics.html

Numbers here are real, published vehicle-population figures. They are kept
separate from `factors.py` (which holds illustrative emission-factor
assumptions) so the provenance of each dataset is unambiguous.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FleetSegment:
    type: str
    count_2025: int
    #: assumed average annual mileage, km/yr (editable assumption, not an
    #: official LTA figure -- swap in odometer/fuel-sales data for production use)
    default_annual_km: int


FLEET_2025: tuple[FleetSegment, ...] = (
    FleetSegment("Cars & station wagons", 659_889, 17_500),
    FleetSegment("Motorcycles & scooters", 151_234, 7_000),
    FleetSegment("Goods & other vehicles", 143_209, 24_000),
    FleetSegment("Buses", 18_807, 60_000),
    FleetSegment("Taxis", 12_346, 55_000),
)

#: Car population by fuel type, end-of-year, 2015-2025 (LTA Annual Vehicle
#: Statistics 2025, MVP01-4).
CAR_FUEL_TREND: tuple[dict, ...] = (
    {"year": 2015, "Petrol": 587_900, "Diesel": 5_976, "Hybrid": 6_371, "PHEV": 108, "CNG": 1_932, "Electric": 1},
    {"year": 2016, "Petrol": 578_977, "Diesel": 10_364, "Hybrid": 10_075, "PHEV": 125, "CNG": 1_682, "Electric": 12},
    {"year": 2017, "Petrol": 574_443, "Diesel": 15_514, "Hybrid": 20_751, "PHEV": 206, "CNG": 1_006, "Electric": 314},
    {"year": 2018, "Petrol": 569_673, "Diesel": 17_253, "Hybrid": 27_179, "PHEV": 380, "CNG": 386, "Electric": 560},
    {"year": 2019, "Petrol": 574_967, "Diesel": 18_049, "Hybrid": 35_718, "PHEV": 473, "CNG": 250, "Electric": 1_120},
    {"year": 2020, "Petrol": 572_132, "Diesel": 18_076, "Hybrid": 41_845, "PHEV": 552, "CNG": 202, "Electric": 1_217},
    {"year": 2021, "Petrol": 568_376, "Diesel": 18_136, "Hybrid": 54_820, "PHEV": 692, "CNG": 164, "Electric": 2_942},
    {"year": 2022, "Petrol": 558_729, "Diesel": 18_261, "Hybrid": 65_882, "PHEV": 1_101, "CNG": 143, "Electric": 6_531},
    {"year": 2023, "Petrol": 540_605, "Diesel": 18_037, "Hybrid": 79_256, "PHEV": 1_359, "CNG": 85, "Electric": 11_941},
    {"year": 2024, "Petrol": 513_943, "Diesel": 16_775, "Hybrid": 99_157, "PHEV": 1_556, "CNG": 74, "Electric": 26_225},
    {"year": 2025, "Petrol": 475_455, "Diesel": 14_101, "Hybrid": 118_695, "PHEV": 2_449, "CNG": 68, "Electric": 49_110},
)


def total_fleet_2025() -> int:
    return sum(seg.count_2025 for seg in FLEET_2025)


def latest_ev_car_population() -> int:
    """Pure-electric car population in the most recent year of CAR_FUEL_TREND."""
    return CAR_FUEL_TREND[-1]["Electric"]
