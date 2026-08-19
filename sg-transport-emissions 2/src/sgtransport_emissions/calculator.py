"""Core emissions calculation logic."""

from __future__ import annotations

from dataclasses import dataclass

from .energy import (
    FLEET_SEGMENT_COMBUSTION_FUEL,
    gj_to_ktoe,
    kg_co2_to_gj,
    ktoe_to_twh,
    kwh_to_ktoe,
)
from .factors import DEFAULT_FACTORS_GCO2_PER_KM, factor_key, valid_fuels_for
from .fleet_data import FLEET_2025, latest_ev_car_population
from .grid import GridAssumptions, ev_factor_gco2_per_km

#: Vehicle/fuel keys whose default factor is derived from the grid rather
#: than a fixed fuel-combustion assumption.
GRID_DERIVED_KEYS = ("Car — Electric", "Motorcycle — Electric", "Bus — Electric")

#: kg CO2 absorbed by one mature tree per year (commonly cited rough figure)
KG_CO2_PER_TREE_YEAR = 21.0

#: kg CO2e for one economy-class SIN-BKK one-way flight (rough per-passenger figure)
KG_CO2_PER_SIN_BKK_FLIGHT = 90.0


class UnknownVehicleFuelError(ValueError):
    """Raised when a vehicle/fuel combination has no known emission factor."""


@dataclass
class TripResult:
    vehicle: str
    fuel: str
    distance_km: float
    factor_gco2_per_km: float
    kg_co2e: float
    #: Electricity consumed, kWh. Zero for non-electric vehicle/fuel combos.
    electricity_kwh: float = 0.0


@dataclass
class AnnualResult:
    vehicle: str
    fuel: str
    annual_km: float
    factor_gco2_per_km: float
    kg_co2e_per_year: float
    tree_years_equivalent: float
    flights_sin_bkk_equivalent: float
    #: Electricity consumed per year, kWh. Zero for non-electric combos.
    electricity_kwh_per_year: float = 0.0


@dataclass
class FleetSegmentResult:
    type: str
    vehicle_count: int
    annual_km_assumed: int
    representative_factor_gco2_per_km: float
    kilotonnes_co2e_per_year: float


@dataclass
class FleetEstimate:
    segments: list[FleetSegmentResult]
    total_kilotonnes_co2e_per_year: float


@dataclass
class ElectricityDemandResult:
    """National electricity demand from Singapore's electric car fleet."""

    ev_population: int
    annual_km_assumed: int
    kwh_per_km: float
    annual_kwh: float
    annual_gwh: float


@dataclass
class NationalEnergyEstimate:
    """
    Total road transport final energy consumption, combustion + electricity,
    expressed the way national energy statistics do (ktoe), converted to TWh.
    """

    combustion_ktoe: float
    electricity_ktoe: float
    total_ktoe: float
    total_twh: float


class Calculator:
    """
    Emissions calculator for Singapore road transport.

    Parameters
    ----------
    factors:
        Optional override dict mapping "<Vehicle> — <Fuel>" -> gCO2e/km.
        Unspecified keys fall back to `DEFAULT_FACTORS_GCO2_PER_KM`, except
        electric vehicle/bus keys, which are derived from `grid` (below)
        unless explicitly present in this dict.
    grid:
        Grid assumptions (emission factor + EV energy consumption) used to
        derive electric-vehicle factors. Defaults to the latest published
        Singapore grid emission factor. Pass a custom `GridAssumptions` to
        model a cleaner future grid, a different market's grid, etc.
    """

    def __init__(
        self,
        factors: dict[str, float] | None = None,
        grid: GridAssumptions | None = None,
    ):
        self.grid = grid or GridAssumptions()
        overrides = factors or {}

        merged: dict[str, float] = dict(DEFAULT_FACTORS_GCO2_PER_KM)
        for key in GRID_DERIVED_KEYS:
            merged[key] = ev_factor_gco2_per_km(key, self.grid)
        merged.update(overrides)  # explicit overrides always win

        self.factors: dict[str, float] = merged

    def factor_for(self, vehicle: str, fuel: str) -> float:
        if fuel not in valid_fuels_for(vehicle):
            raise UnknownVehicleFuelError(
                f"{fuel!r} is not a valid fuel/powertrain for vehicle class {vehicle!r}. "
                f"Valid options: {valid_fuels_for(vehicle)}"
            )
        key = factor_key(vehicle, fuel)
        if key not in self.factors:
            raise UnknownVehicleFuelError(f"No emission factor registered for {key!r}")
        return self.factors[key]

    def trip(self, vehicle: str, fuel: str, distance_km: float) -> TripResult:
        """CO2e for a single one-off trip."""
        if distance_km < 0:
            raise ValueError("distance_km must be non-negative")
        f = self.factor_for(vehicle, fuel)
        key = factor_key(vehicle, fuel)
        electricity_kwh = distance_km * self.grid.energy_for(key) if key in GRID_DERIVED_KEYS else 0.0
        return TripResult(
            vehicle=vehicle,
            fuel=fuel,
            distance_km=distance_km,
            factor_gco2_per_km=f,
            kg_co2e=(distance_km * f) / 1000,
            electricity_kwh=electricity_kwh,
        )

    def annual(self, vehicle: str, fuel: str, distance_km: float, period: str = "day") -> AnnualResult:
        """
        CO2e projected over a year, given a recurring distance.

        `period` is one of "day", "week", or "year" (distance_km is already
        annual if period == "year").
        """
        multiplier = {"day": 365, "week": 52, "year": 1}.get(period)
        if multiplier is None:
            raise ValueError('period must be one of "day", "week", "year"')
        if distance_km < 0:
            raise ValueError("distance_km must be non-negative")

        f = self.factor_for(vehicle, fuel)
        key = factor_key(vehicle, fuel)
        annual_km = distance_km * multiplier
        kg_co2e = (annual_km * f) / 1000
        electricity_kwh_per_year = annual_km * self.grid.energy_for(key) if key in GRID_DERIVED_KEYS else 0.0

        return AnnualResult(
            vehicle=vehicle,
            fuel=fuel,
            annual_km=annual_km,
            factor_gco2_per_km=f,
            kg_co2e_per_year=kg_co2e,
            tree_years_equivalent=kg_co2e / KG_CO2_PER_TREE_YEAR,
            flights_sin_bkk_equivalent=kg_co2e / KG_CO2_PER_SIN_BKK_FLIGHT,
            electricity_kwh_per_year=electricity_kwh_per_year,
        )

    def fleet_estimate(
        self,
        mileage_overrides: dict[str, int] | None = None,
        representative_factors: dict[str, float] | None = None,
    ) -> FleetEstimate:
        """
        Top-down national estimate: population x assumed annual mileage x a
        representative emission factor, per fleet segment.

        This is illustrative, not an official inventory -- see README.
        """
        mileage_overrides = mileage_overrides or {}
        default_rep_factors = {
            "Cars & station wagons": 0.72 * self.factors["Car — Petrol"] + 0.28 * self.factors["Car — Hybrid"],
            "Motorcycles & scooters": self.factors["Motorcycle — Petrol"],
            "Goods & other vehicles": self.factors["Goods vehicle — Diesel (light)"],
            "Buses": self.factors["Bus — Diesel"],
            "Taxis": self.factors["Taxi — Hybrid"],
        }
        rep_factors = {**default_rep_factors, **(representative_factors or {})}

        segments: list[FleetSegmentResult] = []
        for seg in FLEET_2025:
            km = mileage_overrides.get(seg.type, seg.default_annual_km)
            rf = rep_factors[seg.type]
            kt = (seg.count_2025 * km * rf) / 1e9  # g -> kt
            segments.append(
                FleetSegmentResult(
                    type=seg.type,
                    vehicle_count=seg.count_2025,
                    annual_km_assumed=km,
                    representative_factor_gco2_per_km=rf,
                    kilotonnes_co2e_per_year=kt,
                )
            )

        total = sum(s.kilotonnes_co2e_per_year for s in segments)
        return FleetEstimate(segments=segments, total_kilotonnes_co2e_per_year=total)

    def ev_fleet_electricity_demand(
        self,
        ev_population: int | None = None,
        annual_km: int | None = None,
    ) -> ElectricityDemandResult:
        """
        Estimate national electricity demand from Singapore's electric car
        fleet: population x assumed annual mileage x energy consumption
        (kWh/km).

        Defaults to the real 2025 electric car population (LTA Annual
        Vehicle Statistics) and the default car mileage assumption
        (`FLEET_2025`). This covers cars only -- electric motorcycle and
        bus populations aren't separately published by LTA, so pass your
        own `ev_population`/`annual_km` to extend this to other segments.
        """
        if ev_population is None:
            ev_population = latest_ev_car_population()
        if annual_km is None:
            annual_km = next(seg.default_annual_km for seg in FLEET_2025 if seg.type == "Cars & station wagons")

        kwh_per_km = self.grid.energy_for("Car — Electric")
        annual_kwh = ev_population * annual_km * kwh_per_km

        return ElectricityDemandResult(
            ev_population=ev_population,
            annual_km_assumed=annual_km,
            kwh_per_km=kwh_per_km,
            annual_kwh=annual_kwh,
            annual_gwh=annual_kwh / 1e6,
        )

    def national_energy_estimate(
        self,
        mileage_overrides: dict[str, int] | None = None,
        representative_factors: dict[str, float] | None = None,
        ev_population: int | None = None,
        ev_annual_km: int | None = None,
    ) -> NationalEnergyEstimate:
        """
        Total road transport final energy consumption, in ktoe (matching
        EMA's Singapore Energy Statistics units) and TWh.

        Combines two independently-sourced pieces:
        - Combustion energy: backed out from `fleet_estimate()`'s CO2 per
          segment via IPCC's kg CO2/GJ combustion factors (see `energy.py`).
        - Electricity: from `ev_fleet_electricity_demand()`.

        This is a derived, illustrative estimate like the rest of this
        package -- not an official EMA/NEA energy balance.
        """
        fleet = self.fleet_estimate(mileage_overrides=mileage_overrides, representative_factors=representative_factors)

        combustion_gj = 0.0
        for seg in fleet.segments:
            fuel = FLEET_SEGMENT_COMBUSTION_FUEL[seg.type]
            kg_co2 = seg.kilotonnes_co2e_per_year * 1e6  # kt -> kg
            combustion_gj += kg_co2_to_gj(kg_co2, fuel)
        combustion_ktoe = gj_to_ktoe(combustion_gj)

        demand = self.ev_fleet_electricity_demand(ev_population=ev_population, annual_km=ev_annual_km)
        electricity_ktoe = kwh_to_ktoe(demand.annual_kwh)

        total_ktoe = combustion_ktoe + electricity_ktoe

        return NationalEnergyEstimate(
            combustion_ktoe=combustion_ktoe,
            electricity_ktoe=electricity_ktoe,
            total_ktoe=total_ktoe,
            total_twh=ktoe_to_twh(total_ktoe),
        )
