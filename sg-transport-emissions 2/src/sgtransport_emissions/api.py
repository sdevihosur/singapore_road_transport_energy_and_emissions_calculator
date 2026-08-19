"""
FastAPI service exposing the emissions calculator.

Run locally:
    uvicorn sgtransport_emissions.api:app --reload

Then visit http://127.0.0.1:8000/docs for interactive API docs.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .calculator import Calculator, UnknownVehicleFuelError
from .factors import all_vehicle_names, valid_fuels_for
from .fleet_data import CAR_FUEL_TREND, FLEET_2025
from .grid import (
    DEFAULT_GRID_SOURCES,
    EV_ENERGY_KWH_PER_KM,
    FUEL_MIX_2024_PCT,
    GEF_OM_KGCO2_PER_KWH,
    GRID_DECARBONISATION_OUTLOOK,
    GridAssumptions,
    GridSource,
    blended_gef,
)

app = FastAPI(
    title="SG Road Transport Emissions API",
    description="Trip-level and national fleet-level CO2e estimates for Singapore road transport.",
    version="0.3.0",
)

_calc = Calculator()


class GridSourceRequest(BaseModel):
    name: str
    share_pct: float = Field(..., ge=0)
    factor_kgco2_per_kwh: float = Field(..., ge=0)


class TripRequest(BaseModel):
    vehicle: str = Field(..., examples=["Car"])
    fuel: str = Field(..., examples=["Petrol"])
    distance_km: float = Field(..., ge=0, examples=[20])
    grid_factor_kgco2_per_kwh: float | None = Field(
        None,
        description="Direct override of the grid emission factor used for electric vehicles/buses. "
        "Takes precedence over `grid_sources` if both are given.",
        ge=0,
    )
    grid_sources: list[GridSourceRequest] | None = Field(
        None,
        description="Electricity supply mix (name, % share, own kgCO2/kWh factor) to blend into a "
        "grid factor instead of a single number. Add/remove/edit sources freely; shares are "
        "normalized automatically.",
    )


class AnnualRequest(TripRequest):
    period: str = Field("day", pattern="^(day|week|year)$")


def _calculator_for(req: TripRequest) -> Calculator:
    if req.grid_factor_kgco2_per_kwh is not None:
        return Calculator(grid=GridAssumptions(gef_kgco2_per_kwh=req.grid_factor_kgco2_per_kwh))
    if req.grid_sources:
        sources = tuple(
            GridSource(s.name, s.share_pct, s.factor_kgco2_per_kwh) for s in req.grid_sources
        )
        return Calculator(grid=GridAssumptions(sources=sources))
    return _calc


@app.get("/vehicles")
def list_vehicles():
    """List valid vehicle classes and their available fuel/powertrain options."""
    return {v: valid_fuels_for(v) for v in all_vehicle_names()}


@app.get("/grid")
def grid_reference():
    """
    Singapore electricity grid reference data used to derive EV emission
    factors: the grid emission factor by year, 2024 fuel mix, and the
    assumed energy consumption (kWh/km) used for EVs and electric buses.
    """
    return {
        "grid_emission_factor_kgco2_per_kwh_by_year": GEF_OM_KGCO2_PER_KWH,
        "fuel_mix_2024_pct": FUEL_MIX_2024_PCT,
        "ev_energy_kwh_per_km": EV_ENERGY_KWH_PER_KM,
        "decarbonisation_outlook": GRID_DECARBONISATION_OUTLOOK,
    }


@app.get("/grid/sources")
def grid_default_sources():
    """
    Default editable electricity supply sources (name, % share, illustrative
    emission factor) and the blended grid factor they produce. POST an
    edited/extended list to /trip or /annual via `grid_sources` to see the
    effect on EV emissions.
    """
    return {
        "sources": [
            {"name": s.name, "share_pct": s.share_pct, "factor_kgco2_per_kwh": s.factor_kgco2_per_kwh}
            for s in DEFAULT_GRID_SOURCES
        ],
        "blended_gef_kgco2_per_kwh": blended_gef(DEFAULT_GRID_SOURCES),
    }


@app.post("/trip")
def calculate_trip(req: TripRequest):
    calc = _calculator_for(req)
    try:
        result = calc.trip(req.vehicle, req.fuel, req.distance_km)
    except UnknownVehicleFuelError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return result


@app.post("/annual")
def calculate_annual(req: AnnualRequest):
    calc = _calculator_for(req)
    try:
        result = calc.annual(req.vehicle, req.fuel, req.distance_km, req.period)
    except UnknownVehicleFuelError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return result


@app.get("/fleet")
def fleet_reference():
    """Return the 2025 fleet composition reference data."""
    return {seg.type: {"count_2025": seg.count_2025, "default_annual_km": seg.default_annual_km} for seg in FLEET_2025}


@app.get("/fleet/trend")
def fleet_fuel_trend():
    """Return the 2015-2025 car population by fuel-type trend."""
    return CAR_FUEL_TREND


@app.get("/fleet/estimate")
def fleet_estimate():
    """Top-down national sector emissions estimate (see calculator docstring for caveats)."""
    estimate = _calc.fleet_estimate()
    return estimate


@app.get("/fleet/electricity-demand")
def fleet_electricity_demand(
    ev_population: int | None = None,
    annual_km: int | None = None,
):
    """
    Estimate national electricity demand (kWh/GWh per year) from Singapore's
    electric car fleet. Defaults to the real 2025 EV car population and the
    default car mileage assumption -- pass query params to override either.
    """
    return _calc.ev_fleet_electricity_demand(ev_population=ev_population, annual_km=annual_km)


@app.get("/fleet/energy")
def fleet_energy_estimate(
    ev_population: int | None = None,
    ev_annual_km: int | None = None,
):
    """
    Total road transport final energy consumption -- combustion + electricity
    -- in ktoe (matching EMA's Singapore Energy Statistics units) and TWh.
    """
    return _calc.national_energy_estimate(ev_population=ev_population, ev_annual_km=ev_annual_km)
