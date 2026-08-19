# sg-transport-emissions

A CO2e calculator for Singapore road transport — trip-level, annual, and
national fleet-level estimates — built as a small, tested Python package
with a FastAPI service on top.

Real 2025 vehicle population and 2015–2025 fuel-mix data comes from
[LTA's Annual Vehicle Statistics](https://www.lta.gov.sg/content/ltagov/en/who_we_are/statistics_and_publications/statistics.html).
Emission factors are documented, editable defaults (IPCC / GHG Protocol
Tier 1 combustion factors, and Singapore's grid factor for EVs) — this is
explicitly **not** an official NEA/LTA emissions inventory; see
[Methodology & caveats](#methodology--caveats).

## Why this exists

A companion interactive dashboard (React/Recharts) covers the same
calculations visually. This repo is the engineering counterpart: a
tested, typed, pip-installable package plus a small API, so the logic
isn't locked inside a UI.

## Install

```bash
git clone https://github.com/ShidduDevihosur/sg-transport-emissions.git
cd sg-transport-emissions
pip install -e ".[dev]"
```

## Quick start

```python
from sgtransport_emissions import Calculator

calc = Calculator()

trip = calc.trip("Car", "Petrol", distance_km=20)
print(trip.kg_co2e)  # 3.3 kg CO2e

commute = calc.annual("Car", "Electric", distance_km=18, period="day")
print(commute.kg_co2e_per_year)

estimate = calc.fleet_estimate()
print(estimate.total_kilotonnes_co2e_per_year)
```

See [`examples/example_usage.py`](examples/example_usage.py) for a fuller walkthrough.

## Run the API

```bash
uvicorn sgtransport_emissions.api:app --reload
```

Then open `http://127.0.0.1:8000/docs` for interactive Swagger docs.

| Endpoint | Description |
|---|---|
| `GET /vehicles` | Valid vehicle classes and fuel/powertrain options |
| `GET /grid` | Grid emission factor by year, 2024 fuel mix, EV energy assumptions |
| `GET /grid/sources` | Default editable supply sources + the blended factor they produce |
| `POST /trip` | CO2e for a single trip (optionally override the grid via a factor or a source list) |
| `POST /annual` | CO2e projected over a year from a recurring distance |
| `GET /fleet` | 2025 fleet composition reference data |
| `GET /fleet/trend` | 2015–2025 car population by fuel type |
| `GET /fleet/estimate` | Top-down national sector emissions estimate |
| `GET /fleet/electricity-demand` | National electricity demand (kWh/GWh) from Singapore's EV car fleet |
| `GET /fleet/energy` | Total road transport energy use — combustion + electricity — in ktoe and TWh |

## Run tests

```bash
pytest -v
```

CI runs the same suite (plus lint) on Python 3.10–3.12 via GitHub Actions
on every push and PR — see [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Project structure

```
src/sgtransport_emissions/
  factors.py      # emission factor constants & vehicle/fuel taxonomy
  fleet_data.py    # real LTA 2025 vehicle population & fuel-mix trend data
  calculator.py    # core calculation logic (trip / annual / fleet estimate)
  api.py           # FastAPI service exposing the calculator
tests/             # pytest suite, one file per module
examples/           # runnable usage examples
```

## Electricity supply / grid factor

An EV's tailpipe emissions are zero, but its *well-to-wheel* emissions
depend on how the electricity charging it was generated. This package
derives the EV emission factor rather than hardcoding it:

```
gCO2e/km = grid emission factor (kgCO2/kWh) × energy consumption (kWh/km) × 1000
```

- **Grid emission factor**: Singapore's latest published Grid Emission
  Factor (Operating Margin) is **0.402 kgCO2/kWh (2024)**, down from 0.412
  in 2023 — driven by more solar and more efficient generation
  ([EMA, Singapore Energy Statistics, Chapter 2](https://www.ema.gov.sg/resources/singapore-energy-statistics/chapter2)).
  2024's generation mix was 94.0% natural gas, 2.7% other energy products
  (waste/biomass/imports), 2.1% solar PV, 1.2% coal & petroleum.
- **EV energy consumption**: assumed 0.17 kWh/km for cars, 1.00 kWh/km for
  buses — real-world figures vary by model, driving style, and aircon use.
- **Outlook**: Singapore targets importing ~6 GW of low-carbon electricity
  by 2035 (~1/3 of demand), and has imported hydropower from Laos since
  2022 ([NCCS](https://www.nccs.gov.sg/singapores-climate-action/mitigation-efforts/power/)).
  No official year-by-year GEF forecast exists, so this package doesn't
  project future values — only today's — but you can model a scenario
  yourself:

```python
from sgtransport_emissions import Calculator, GridAssumptions

# "what if the grid were as clean as 0.15 kgCO2/kWh" (an illustrative future scenario)
calc = Calculator(grid=GridAssumptions(gef_kgco2_per_kwh=0.15))
calc.trip("Car", "Electric", distance_km=20)
```

### Modeling the supply mix as individual sources

Instead of one blended number, you can specify the grid as a list of
supply sources — add a new one, remove one, or edit any share/factor — and
let the package blend them into a grid factor for you:

```python
from sgtransport_emissions import Calculator, GridAssumptions, GridSource, DEFAULT_GRID_SOURCES, blended_gef

# start from the default 2024 mix and add a new low-carbon import
sources = (
    *DEFAULT_GRID_SOURCES,
    GridSource("Imported Hydropower (new)", share_pct=20, factor_kgco2_per_kwh=0.02),
)
print(blended_gef(sources))  # -> lower than the 0.402 default

calc = Calculator(grid=GridAssumptions(sources=sources))
calc.trip("Car", "Electric", distance_km=20)  # reflects the new mix
```

Shares don't need to sum to 100 — they're normalized automatically. The
`/grid/sources` API endpoint returns the default mix and blended factor, and
`/trip` / `/annual` accept a `grid_sources` list to do the same over HTTP.
The interactive dashboard exposes this as an editable table with add/remove
buttons and a few one-click presets (hydropower import, regional solar/wind
import, etc.) for exploring scenarios.

The `/grid` API endpoint returns the same reference data (GEF by year, 2024
fuel mix, EV energy assumptions) for use in a frontend.

## Electricity consumption

Every `trip()`/`annual()` result also reports how much electricity an
electric vehicle actually drew (`electricity_kwh` / `electricity_kwh_per_year`)
— zero for non-electric combos, so it's always safe to read:

```python
calc.trip("Car", "Electric", distance_km=20).electricity_kwh  # -> 3.4 kWh
```

For a national picture, `ev_fleet_electricity_demand()` estimates how much
electricity Singapore's electric car fleet draws per year, using the real
2025 EV car population (49,110, LTA) and the default mileage assumption:

```python
demand = calc.ev_fleet_electricity_demand()
print(demand.annual_gwh)  # ~146 GWh/yr
```

This covers cars only — LTA doesn't separately publish electric motorcycle
or bus population figures, so pass your own `ev_population`/`annual_km` to
extend the estimate to those segments.

## Total energy consumption (ktoe / TWh)

Beyond CO2 and electricity, `national_energy_estimate()` gives the whole
road transport sector's **final energy consumption** — combustion fuel plus
electricity — in the units Singapore's own energy statistics use
(kilotonnes of oil equivalent, ktoe), converted to TWh for an intuitive
headline number:

```python
energy = calc.national_energy_estimate()
print(energy.total_ktoe, energy.total_twh)
# combustion_ktoe and electricity_ktoe are broken out separately too
```

**Methodology:** rather than introducing a third assumption (litres of fuel
per 100km, which this package doesn't model anywhere else), combustion
energy is backed out from CO2 already computed in `fleet_estimate()`, using
IPCC's own published CO2-per-unit-energy combustion factors:

```
GJ of fuel burned = kg CO2 emitted ÷ IPCC factor (kg CO2/GJ)
  Petrol: 69.3 kg CO2/GJ   Diesel: 74.1 kg CO2/GJ   (IPCC 2006 Guidelines, Vol. 2, Table 1.4)
```

Electricity energy comes from `ev_fleet_electricity_demand()`. Both are
converted to ktoe using the IEA's standard definition (1 toe = 41.868 GJ =
11.63 MWh), then summed and converted to TWh (1 ktoe = 0.01163 TWh). All of
these conversion constants live in `energy.py`, with sources in the
docstring.

Like everything else in this package, this is a derived, illustrative
estimate — not an official EMA/NEA energy balance.

## Methodology & caveats

- **Vehicle population, fuel-mix, and grid emission factor figures are
  real**, sourced from LTA's Annual Vehicle Statistics 2025 and EMA's
  Singapore Energy Statistics (see docstrings in `fleet_data.py` and
  `grid.py` for exact sources).
- **Combustion-based emission factors are illustrative defaults**, not
  certified values: petrol combustion ≈ 2.31 kgCO2/L, diesel ≈ 2.68 kgCO2/L
  (IPCC/GHG Protocol Tier 1 conventions).
- **The national fleet estimate is top-down**: population × assumed annual
  mileage × a representative per-segment factor. It is meant to demonstrate
  the calculation approach, not to replace NEA's official GHG inventory.
  Swap in measured fuel-sales or odometer data (`Calculator(factors=...)`,
  `fleet_estimate(mileage_overrides=...)`) for anything production-grade.

