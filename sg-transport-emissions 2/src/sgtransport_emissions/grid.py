"""
Singapore electricity grid data, used to derive the well-to-wheel emission
factor for electric vehicles (an EV is only as clean as the grid charging it).

Source: EMA, Singapore Energy Statistics (SES), Chapter 2 - Energy
Transformation. https://www.ema.gov.sg/resources/singapore-energy-statistics/chapter2

Two distinct EMA metrics matter here:

- Grid Emission Factor (GEF), Operating Margin (OM): the generation-weighted
  average CO2 emitted per unit of *net electricity generation* across the
  whole system. This is the right number for "what does 1 kWh from the wall
  actually cost in CO2, on average, today".
- Build Margin (BM): the average factor of the five most recently built
  power plants. Trends lower than OM because new plants are more efficient.
  Useful for questions like "what's the marginal impact of new demand" but
  NOT used for the EV factor below -- we use OM, matching how most transport
  GHG accounting treats electricity as a fuel.

This module supports two ways of specifying "the grid":

1. A single blended number (`gef_kgco2_per_kwh`) -- fast, matches EMA's
   headline published figure.
2. A list of `GridSource` entries (name, % share, own emission factor) that
   get combined into a share-weighted blend via `blended_gef()`. This lets
   you add/remove/edit individual supply sources (e.g. model a new
   hydropower import, or a coal phase-out) and see the resulting grid
   factor -- and therefore EV factor -- update.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Average Grid Emission Factor (Operating Margin), kg CO2 / kWh, by year.
#: Confirmed values from EMA SES Chapter 2 (accessed 2026).
GEF_OM_KGCO2_PER_KWH: dict[int, float] = {
    2023: 0.412,
    2024: 0.402,
}

#: 2024 full-year generation fuel mix, % of total (EMA SES Chapter 2).
FUEL_MIX_2024_PCT: dict[str, float] = {
    "Natural Gas": 94.0,
    "Other Energy Products": 2.7,  # municipal waste, biomass, imports
    "Solar PV": 2.1,
    "Coal & Petroleum Products": 1.2,
}

#: Most recently referenced Build Margin factor, kg CO2/kWh -- included for
#: context only; not used in the EV factor calculation below.
BM_KGCO2_PER_KWH_REFERENCE = 0.406

#: Singapore's stated electricity-import target: importing around 6 GW of
#: low-carbon electricity by 2035 (up from an initial 4 GW target), expected
#: to supply roughly a third of demand then. Singapore has imported
#: hydropower from Laos since June 2022 as a pathfinder for the ASEAN Power
#: Grid. (Source: NCCS, "Power".) This is context, not a numeric forecast --
#: no specific future GEF value is asserted here.
GRID_DECARBONISATION_OUTLOOK = (
    "Singapore targets importing ~6 GW of low-carbon electricity by 2035 "
    "(~1/3 of projected demand), alongside a growing share of solar. The "
    "grid emission factor is expected to keep falling from today's ~0.40 "
    "kgCO2/kWh, but no official year-by-year forecast is published, so this "
    "package does not project future GEF values -- only today's."
)

LATEST_GEF_YEAR = max(GEF_OM_KGCO2_PER_KWH)
LATEST_GEF_KGCO2_PER_KWH = GEF_OM_KGCO2_PER_KWH[LATEST_GEF_YEAR]

#: Typical energy consumption assumptions, kWh per vehicle-km. Illustrative
#: (real-world figures vary by model, driving style, and aircon use).
EV_ENERGY_KWH_PER_KM: dict[str, float] = {
    "Car — Electric": 0.17,
    "Motorcycle — Electric": 0.04,
    "Bus — Electric": 1.00,
}


@dataclass(frozen=True)
class GridSource:
    """
    One contributor to the electricity supply mix.

    `factor_kgco2_per_kwh` is a technology-level emission factor, not an
    officially published per-source EMA figure (EMA publishes the blended
    GEF, not a fuel-by-fuel breakdown) -- treat these as illustrative and
    edit freely to match a better source or to model a scenario.
    """

    name: str
    share_pct: float
    factor_kgco2_per_kwh: float


#: Default supply mix: real 2024 shares (EMA SES Ch.2) paired with
#: illustrative per-technology factors, calibrated so the blended total
#: lands close to the published 2024 GEF (0.402 kgCO2/kWh).
DEFAULT_GRID_SOURCES: tuple[GridSource, ...] = (
    GridSource("Natural Gas", 94.0, 0.412),
    GridSource("Other Energy Products (waste, biomass, imports)", 2.7, 0.150),
    GridSource("Solar PV", 2.1, 0.0),
    GridSource("Coal & Petroleum Products", 1.2, 0.85),
)


def blended_gef(sources: tuple[GridSource, ...] | list[GridSource]) -> float:
    """Share-weighted average grid emission factor across a list of sources."""
    total_share = sum(s.share_pct for s in sources)
    if total_share <= 0:
        raise ValueError("Total share of grid sources must be greater than zero")
    weighted = sum(s.share_pct * s.factor_kgco2_per_kwh for s in sources)
    return weighted / total_share


@dataclass(frozen=True)
class GridAssumptions:
    """
    Bundle of grid-related assumptions used to derive EV emission factors.

    Precedence when resolving the grid factor:
      1. `gef_kgco2_per_kwh`, if set -- a direct override.
      2. `sources`, if set -- blended via `blended_gef()`.
      3. Singapore's latest published GEF (`LATEST_GEF_KGCO2_PER_KWH`).
    """

    gef_kgco2_per_kwh: float | None = None
    sources: tuple[GridSource, ...] | None = None
    ev_energy_kwh_per_km: dict[str, float] | None = None

    def resolved_gef(self) -> float:
        if self.gef_kgco2_per_kwh is not None:
            return self.gef_kgco2_per_kwh
        if self.sources is not None:
            return blended_gef(self.sources)
        return LATEST_GEF_KGCO2_PER_KWH

    def energy_for(self, key: str) -> float:
        overrides = self.ev_energy_kwh_per_km or {}
        return overrides.get(key, EV_ENERGY_KWH_PER_KM.get(key, 0.17))


def ev_factor_gco2_per_km(key: str, assumptions: GridAssumptions | None = None) -> float:
    """
    Derive a well-to-wheel emission factor (gCO2e/km) for an electric
    vehicle/fuel key (e.g. "Car — Electric") from the grid emission factor
    and an assumed energy-consumption rate.

        gCO2e/km = grid_factor (kgCO2/kWh) x energy (kWh/km) x 1000
    """
    a = assumptions or GridAssumptions()
    kwh_per_km = a.energy_for(key)
    return a.resolved_gef() * kwh_per_km * 1000
