import pytest

from sgtransport_emissions.energy import (
    COMBUSTION_KGCO2_PER_GJ,
    FLEET_SEGMENT_COMBUSTION_FUEL,
    GJ_PER_KTOE,
    KWH_PER_KTOE,
    TWH_PER_KTOE,
    gj_to_ktoe,
    kg_co2_to_gj,
    ktoe_to_twh,
    kwh_to_ktoe,
)


def test_ktoe_to_twh_known_value():
    # 1 ktoe = 0.01163 TWh (IEA standard)
    assert ktoe_to_twh(1) == pytest.approx(0.01163)


def test_gj_to_ktoe_known_value():
    # 41,868 GJ = 1 ktoe
    assert gj_to_ktoe(41_868) == pytest.approx(1.0)


def test_kwh_to_ktoe_known_value():
    # 11,630,000 kWh = 1 ktoe
    assert kwh_to_ktoe(11_630_000) == pytest.approx(1.0)


def test_kg_co2_to_gj_petrol():
    # 69.3 kg CO2 = 1 GJ of petrol combustion energy
    assert kg_co2_to_gj(69.3, "Petrol") == pytest.approx(1.0)


def test_kg_co2_to_gj_diesel():
    assert kg_co2_to_gj(74.1, "Diesel") == pytest.approx(1.0)


def test_kg_co2_to_gj_unknown_fuel_raises():
    with pytest.raises(ValueError):
        kg_co2_to_gj(100, "Hydrogen")


def test_diesel_denser_in_co2_than_petrol_per_gj():
    # Same energy, diesel emits more CO2 per GJ than petrol (per IPCC defaults)
    assert COMBUSTION_KGCO2_PER_GJ["Diesel"] > COMBUSTION_KGCO2_PER_GJ["Petrol"]


def test_every_fleet_segment_has_a_combustion_fuel_mapping():
    from sgtransport_emissions.fleet_data import FLEET_2025

    for seg in FLEET_2025:
        assert seg.type in FLEET_SEGMENT_COMBUSTION_FUEL
        assert FLEET_SEGMENT_COMBUSTION_FUEL[seg.type] in COMBUSTION_KGCO2_PER_GJ


def test_unit_constants_internally_consistent():
    # GJ_PER_KTOE and TWH_PER_KTOE should agree: converting 1 ktoe -> GJ -> TWh
    # via the fundamental 1 GJ = 1/3,600,000 TWh relationship should match
    # the direct ktoe->TWh constant to within a small tolerance.
    gj_based_twh = GJ_PER_KTOE / 3_600_000
    assert gj_based_twh == pytest.approx(TWH_PER_KTOE, rel=1e-3)


def test_kwh_and_gj_ktoe_constants_consistent():
    # 1 ktoe should be the same regardless of which path you take to it
    assert kwh_to_ktoe(KWH_PER_KTOE) == pytest.approx(gj_to_ktoe(GJ_PER_KTOE))
