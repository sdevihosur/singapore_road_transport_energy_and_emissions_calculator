import pytest

from sgtransport_emissions.calculator import GRID_DERIVED_KEYS, Calculator
from sgtransport_emissions.factors import (
    DEFAULT_FACTORS_GCO2_PER_KM,
    all_vehicle_names,
    factor_key,
    valid_fuels_for,
)
from sgtransport_emissions.fleet_data import (
    CAR_FUEL_TREND,
    FLEET_2025,
    total_fleet_2025,
)


def test_all_vehicle_names():
    names = all_vehicle_names()
    assert "Car" in names
    assert "Bus" in names
    assert len(names) == 5


def test_valid_fuels_for_car():
    fuels = valid_fuels_for("Car")
    assert "Petrol" in fuels
    assert "Electric" in fuels


def test_valid_fuels_for_unknown_vehicle_raises():
    with pytest.raises(ValueError):
        valid_fuels_for("Spaceship")


def test_every_vehicle_fuel_combo_has_a_default_factor():
    # Grid-derived keys (electric powertrains) aren't in the static dict --
    # they're computed at Calculator init time -- so check those separately.
    calc = Calculator()
    for name in all_vehicle_names():
        for fuel in valid_fuels_for(name):
            key = factor_key(name, fuel)
            if key in GRID_DERIVED_KEYS:
                assert key in calc.factors, f"Missing grid-derived factor for {key}"
            else:
                assert key in DEFAULT_FACTORS_GCO2_PER_KM, f"Missing factor for {key}"


def test_all_factors_positive():
    assert all(v > 0 for v in DEFAULT_FACTORS_GCO2_PER_KM.values())


def test_fleet_2025_total_matches_lta_published_figure():
    # LTA Annual Vehicle Statistics 2025 total motor vehicle population is
    # approximately 1.0 million across these five segments.
    assert total_fleet_2025() == sum(seg.count_2025 for seg in FLEET_2025)
    assert 900_000 < total_fleet_2025() < 1_100_000


def test_car_fuel_trend_is_chronological_and_complete():
    years = [row["year"] for row in CAR_FUEL_TREND]
    assert years == sorted(years)
    assert years[0] == 2015
    assert years[-1] == 2025
    for row in CAR_FUEL_TREND:
        for fuel in ("Petrol", "Diesel", "Hybrid", "PHEV", "CNG", "Electric"):
            assert fuel in row


def test_electric_car_population_grew_monotonically():
    electrics = [row["Electric"] for row in CAR_FUEL_TREND]
    assert electrics == sorted(electrics)
