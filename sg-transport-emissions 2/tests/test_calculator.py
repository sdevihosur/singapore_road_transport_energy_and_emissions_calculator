import pytest

from sgtransport_emissions.calculator import Calculator, UnknownVehicleFuelError


@pytest.fixture
def calc():
    return Calculator()


def test_trip_basic(calc):
    result = calc.trip("Car", "Petrol", 20)
    assert result.distance_km == 20
    assert result.factor_gco2_per_km == 165
    assert result.kg_co2e == pytest.approx(20 * 165 / 1000)


def test_trip_zero_distance(calc):
    result = calc.trip("Car", "Petrol", 0)
    assert result.kg_co2e == 0


def test_trip_negative_distance_raises(calc):
    with pytest.raises(ValueError):
        calc.trip("Car", "Petrol", -5)


def test_invalid_fuel_for_vehicle_raises(calc):
    with pytest.raises(UnknownVehicleFuelError):
        calc.trip("Bus", "Petrol", 10)


def test_motorcycle_electric_is_valid(calc):
    result = calc.trip("Motorcycle", "Electric", 10)
    assert result.kg_co2e > 0


def test_invalid_vehicle_raises(calc):
    with pytest.raises(ValueError):
        calc.trip("Spaceship", "Petrol", 10)


@pytest.mark.parametrize("period,multiplier", [("day", 365), ("week", 52), ("year", 1)])
def test_annual_periods(calc, period, multiplier):
    result = calc.annual("Car", "Electric", 10, period=period)
    assert result.annual_km == 10 * multiplier
    expected_kg = (10 * multiplier * calc.factors["Car — Electric"]) / 1000
    assert result.kg_co2e_per_year == pytest.approx(expected_kg)


def test_annual_invalid_period_raises(calc):
    with pytest.raises(ValueError):
        calc.annual("Car", "Petrol", 10, period="month")


def test_annual_equivalences_are_positive(calc):
    result = calc.annual("Bus", "Diesel", 100, period="day")
    assert result.tree_years_equivalent > 0
    assert result.flights_sin_bkk_equivalent > 0


def test_custom_factor_override():
    calc = Calculator(factors={"Car — Petrol": 999})
    result = calc.trip("Car", "Petrol", 1)
    assert result.factor_gco2_per_km == 999


def test_fleet_estimate_positive_total(calc):
    estimate = calc.fleet_estimate()
    assert estimate.total_kilotonnes_co2e_per_year > 0
    assert len(estimate.segments) == 5
    assert sum(s.kilotonnes_co2e_per_year for s in estimate.segments) == pytest.approx(
        estimate.total_kilotonnes_co2e_per_year
    )


def test_fleet_estimate_mileage_override_changes_result(calc):
    baseline = calc.fleet_estimate()
    doubled = calc.fleet_estimate(mileage_overrides={"Cars & station wagons": 35000})
    assert doubled.total_kilotonnes_co2e_per_year > baseline.total_kilotonnes_co2e_per_year


# ---------- electricity consumption ----------

def test_trip_electricity_kwh_for_electric_vehicle(calc):
    result = calc.trip("Car", "Electric", 20)
    assert result.electricity_kwh == pytest.approx(20 * 0.17)


def test_trip_electricity_kwh_zero_for_non_electric(calc):
    result = calc.trip("Car", "Petrol", 20)
    assert result.electricity_kwh == 0.0


def test_annual_electricity_kwh_for_electric_vehicle(calc):
    result = calc.annual("Car", "Electric", 10, period="day")
    assert result.electricity_kwh_per_year == pytest.approx(10 * 365 * 0.17)


def test_annual_electricity_kwh_zero_for_non_electric(calc):
    result = calc.annual("Bus", "Diesel", 100, period="day")
    assert result.electricity_kwh_per_year == 0.0


def test_motorcycle_electric_consumes_less_than_car(calc):
    car = calc.trip("Car", "Electric", 20)
    moto = calc.trip("Motorcycle", "Electric", 20)
    assert moto.electricity_kwh < car.electricity_kwh


def test_ev_fleet_electricity_demand_defaults(calc):
    result = calc.ev_fleet_electricity_demand()
    assert result.ev_population == 49_110  # real 2025 LTA figure
    assert result.annual_km_assumed == 17_500
    assert result.annual_kwh == pytest.approx(49_110 * 17_500 * 0.17)
    assert result.annual_gwh == pytest.approx(result.annual_kwh / 1e6)


def test_ev_fleet_electricity_demand_with_overrides(calc):
    result = calc.ev_fleet_electricity_demand(ev_population=100_000, annual_km=20_000)
    assert result.annual_kwh == pytest.approx(100_000 * 20_000 * 0.17)


def test_ev_fleet_electricity_demand_scales_with_cleaner_grid_energy_assumption():
    # A different EV energy-per-km assumption should change electricity demand
    # (note: demand depends on kWh/km, NOT the grid's CO2 factor -- consuming
    # electricity is the same regardless of how clean the grid is).
    from sgtransport_emissions.grid import GridAssumptions

    calc = Calculator(grid=GridAssumptions(ev_energy_kwh_per_km={"Car — Electric": 0.20}))
    result = calc.ev_fleet_electricity_demand()
    assert result.kwh_per_km == 0.20


# ---------- national energy estimate (ktoe / TWh) ----------

def test_national_energy_estimate_positive(calc):
    result = calc.national_energy_estimate()
    assert result.combustion_ktoe > 0
    assert result.electricity_ktoe > 0
    assert result.total_ktoe == pytest.approx(result.combustion_ktoe + result.electricity_ktoe)


def test_national_energy_estimate_twh_matches_ktoe_conversion(calc):
    result = calc.national_energy_estimate()
    assert result.total_twh == pytest.approx(result.total_ktoe * 0.01163)


def test_national_energy_estimate_combustion_dominates_electricity(calc):
    # Singapore's EV car fleet is still a small fraction of the total fleet,
    # so combustion energy should dwarf electricity energy today.
    result = calc.national_energy_estimate()
    assert result.combustion_ktoe > result.electricity_ktoe


def test_national_energy_estimate_higher_mileage_increases_total(calc):
    baseline = calc.national_energy_estimate()
    higher = calc.national_energy_estimate(mileage_overrides={"Cars & station wagons": 35000})
    assert higher.total_ktoe > baseline.total_ktoe


def test_national_energy_estimate_more_evs_increases_electricity_but_not_combustion(calc):
    baseline = calc.national_energy_estimate()
    more_evs = calc.national_energy_estimate(ev_population=500_000)
    assert more_evs.electricity_ktoe > baseline.electricity_ktoe
    assert more_evs.combustion_ktoe == pytest.approx(baseline.combustion_ktoe)
