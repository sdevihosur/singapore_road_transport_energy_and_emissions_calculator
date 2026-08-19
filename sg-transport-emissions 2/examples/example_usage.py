"""
Quick demonstration of the sgtransport_emissions package.

Run with:
    python examples/example_usage.py
"""

from sgtransport_emissions import Calculator, GridAssumptions, GridSource, DEFAULT_GRID_SOURCES, blended_gef

calc = Calculator()

# Single trip
trip = calc.trip("Car", "Petrol", distance_km=20)
print(f"20 km petrol car trip -> {trip.kg_co2e:.2f} kg CO2e")

# Recurring commute, projected annually
commute = calc.annual("Car", "Electric", distance_km=18, period="day")
print(
    f"Daily 18 km EV commute -> {commute.kg_co2e_per_year:.0f} kg CO2e/yr "
    f"(~{commute.tree_years_equivalent:.1f} mature trees/yr to offset), "
    f"using {commute.electricity_kwh_per_year:.0f} kWh/yr of electricity"
)

# National fleet-level estimate
estimate = calc.fleet_estimate()
print(f"\nEstimated national road transport emissions: {estimate.total_kilotonnes_co2e_per_year:,.0f} kt CO2e/yr")
for seg in estimate.segments:
    print(f"  {seg.type:<28} {seg.kilotonnes_co2e_per_year:>8,.0f} kt CO2e/yr")

# Custom emission factor override
custom_calc = Calculator(factors={"Car — Petrol": 140})
print(f"\nWith a custom petrol-car factor: {custom_calc.trip('Car', 'Petrol', 20).kg_co2e:.2f} kg CO2e for 20 km")

# EV emissions are only as clean as the grid charging them. By default we use
# Singapore's latest published grid emission factor (0.402 kgCO2/kWh, 2024).
# Model a cleaner future grid (e.g. after more low-carbon electricity imports):
today_ev = calc.trip("Car", "Electric", distance_km=20)
future_calc = Calculator(grid=GridAssumptions(gef_kgco2_per_kwh=0.15))
future_ev = future_calc.trip("Car", "Electric", distance_km=20)
print(
    f"\nSame 20 km EV trip today vs. a cleaner-grid scenario: "
    f"{today_ev.kg_co2e:.2f} kg CO2e -> {future_ev.kg_co2e:.2f} kg CO2e"
)

# Or model the grid as a mix of individually-editable supply sources instead
# of one blended number -- add a new source and see the blend shift:
print(f"\nDefault supply mix blends to {blended_gef(DEFAULT_GRID_SOURCES):.3f} kgCO2/kWh")
with_hydro_import = (
    *DEFAULT_GRID_SOURCES,
    GridSource("Imported Hydropower (new)", share_pct=20, factor_kgco2_per_kwh=0.02),
)
print(f"Adding a 20%-share hydropower import shifts it to {blended_gef(with_hydro_import):.3f} kgCO2/kWh")

sources_calc = Calculator(grid=GridAssumptions(sources=with_hydro_import))
print(f"That EV trip now costs {sources_calc.trip('Car', 'Electric', 20).kg_co2e:.2f} kg CO2e (vs {today_ev.kg_co2e:.2f} today)")

# National electricity demand from Singapore's real 2025 electric car fleet
demand = calc.ev_fleet_electricity_demand()
print(
    f"\nSingapore's {demand.ev_population:,} electric cars are estimated to draw "
    f"{demand.annual_gwh:,.0f} GWh/yr from the grid ({demand.annual_km_assumed:,} km/yr assumed each)"
)

# Total road transport energy -- combustion + electricity -- in ktoe and TWh
energy = calc.national_energy_estimate()
print(
    f"\nTotal estimated road transport energy use: {energy.total_ktoe:,.0f} ktoe/yr "
    f"({energy.total_twh:.2f} TWh/yr) -- {energy.combustion_ktoe:,.0f} ktoe from fuel combustion, "
    f"{energy.electricity_ktoe:,.0f} ktoe from EV electricity"
)
