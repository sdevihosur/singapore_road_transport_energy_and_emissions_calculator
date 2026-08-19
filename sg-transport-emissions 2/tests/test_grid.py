import pytest

from sgtransport_emissions.calculator import Calculator
from sgtransport_emissions.grid import (
    DEFAULT_GRID_SOURCES,
    GEF_OM_KGCO2_PER_KWH,
    LATEST_GEF_KGCO2_PER_KWH,
    LATEST_GEF_YEAR,
    GridAssumptions,
    GridSource,
    blended_gef,
    ev_factor_gco2_per_km,
)


def test_latest_gef_is_2024_value():
    assert LATEST_GEF_YEAR == 2024
    assert LATEST_GEF_KGCO2_PER_KWH == pytest.approx(0.402)


def test_gef_trend_direction_2023_to_2024():
    # Singapore's grid emission factor fell year-on-year (more solar, more
    # efficient generation) -- confirm the data reflects that.
    assert GEF_OM_KGCO2_PER_KWH[2024] < GEF_OM_KGCO2_PER_KWH[2023]


def test_ev_factor_default_matches_manual_calc():
    # gCO2e/km = grid factor (kgCO2/kWh) x energy (kWh/km) x 1000
    expected = 0.402 * 0.17 * 1000
    assert ev_factor_gco2_per_km("Car — Electric") == pytest.approx(expected)


def test_ev_factor_responds_to_cleaner_grid_assumption():
    dirty = ev_factor_gco2_per_km("Car — Electric", GridAssumptions(gef_kgco2_per_kwh=0.60))
    clean = ev_factor_gco2_per_km("Car — Electric", GridAssumptions(gef_kgco2_per_kwh=0.10))
    assert clean < dirty


def test_calculator_derives_ev_factor_from_grid_by_default():
    calc = Calculator()
    assert calc.factors["Car — Electric"] == pytest.approx(0.402 * 0.17 * 1000)


def test_calculator_accepts_custom_grid_assumptions():
    cleaner_grid = GridAssumptions(gef_kgco2_per_kwh=0.15)  # e.g. a 2035 import-scenario what-if
    calc = Calculator(grid=cleaner_grid)
    assert calc.factors["Car — Electric"] == pytest.approx(0.15 * 0.17 * 1000)
    # a cleaner grid should make an EV trip cheaper in CO2e than the default grid
    default_calc = Calculator()
    assert calc.trip("Car", "Electric", 20).kg_co2e < default_calc.trip("Car", "Electric", 20).kg_co2e


def test_explicit_factor_override_beats_grid_derivation():
    calc = Calculator(factors={"Car — Electric": 999})
    assert calc.factors["Car — Electric"] == 999


def test_bus_electric_also_grid_derived():
    calc = Calculator()
    assert calc.factors["Bus — Electric"] == pytest.approx(0.402 * 1.00 * 1000)


def test_motorcycle_electric_is_grid_derived():
    calc = Calculator()
    assert calc.factors["Motorcycle — Electric"] == pytest.approx(0.402 * 0.04 * 1000)


def test_electric_motorcycle_cheaper_than_petrol():
    calc = Calculator()
    electric = calc.trip("Motorcycle", "Electric", 20).kg_co2e
    petrol = calc.trip("Motorcycle", "Petrol", 20).kg_co2e
    assert electric < petrol


# ---------- source-based grid blending ----------

def test_blended_gef_matches_default_sources_close_to_published_gef():
    result = blended_gef(DEFAULT_GRID_SOURCES)
    assert result == pytest.approx(0.402, abs=0.005)


def test_blended_gef_weighted_average_two_sources():
    sources = (
        GridSource("A", share_pct=50, factor_kgco2_per_kwh=0.4),
        GridSource("B", share_pct=50, factor_kgco2_per_kwh=0.0),
    )
    assert blended_gef(sources) == pytest.approx(0.2)


def test_blended_gef_normalizes_shares_not_summing_to_100():
    sources = (
        GridSource("A", share_pct=1, factor_kgco2_per_kwh=0.4),
        GridSource("B", share_pct=1, factor_kgco2_per_kwh=0.0),
    )
    assert blended_gef(sources) == pytest.approx(0.2)


def test_blended_gef_zero_total_share_raises():
    with pytest.raises(ValueError):
        blended_gef((GridSource("A", share_pct=0, factor_kgco2_per_kwh=0.4),))


def test_adding_a_clean_source_lowers_blended_gef():
    baseline = blended_gef(DEFAULT_GRID_SOURCES)
    with_hydro = blended_gef(
        (*DEFAULT_GRID_SOURCES, GridSource("Imported Hydropower", share_pct=20, factor_kgco2_per_kwh=0.02))
    )
    assert with_hydro < baseline


def test_grid_assumptions_resolves_from_sources_when_no_direct_factor():
    a = GridAssumptions(sources=DEFAULT_GRID_SOURCES)
    assert a.resolved_gef() == pytest.approx(blended_gef(DEFAULT_GRID_SOURCES))


def test_grid_assumptions_direct_factor_beats_sources():
    a = GridAssumptions(gef_kgco2_per_kwh=0.99, sources=DEFAULT_GRID_SOURCES)
    assert a.resolved_gef() == 0.99


def test_grid_assumptions_falls_back_to_latest_published_gef():
    a = GridAssumptions()
    assert a.resolved_gef() == LATEST_GEF_KGCO2_PER_KWH


def test_calculator_accepts_source_based_grid():
    calc = Calculator(grid=GridAssumptions(sources=DEFAULT_GRID_SOURCES))
    assert calc.factors["Car — Electric"] == pytest.approx(blended_gef(DEFAULT_GRID_SOURCES) * 0.17 * 1000)


def test_calculator_with_added_source_changes_ev_trip_emissions():
    default_calc = Calculator()
    cleaner_sources = (*DEFAULT_GRID_SOURCES, GridSource("Regional Solar Import", share_pct=30, factor_kgco2_per_kwh=0.02))
    cleaner_calc = Calculator(grid=GridAssumptions(sources=cleaner_sources))
    assert cleaner_calc.trip("Car", "Electric", 20).kg_co2e < default_calc.trip("Car", "Electric", 20).kg_co2e
