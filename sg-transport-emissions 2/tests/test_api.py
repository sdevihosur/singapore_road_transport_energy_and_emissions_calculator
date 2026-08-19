import pytest
from fastapi.testclient import TestClient

from sgtransport_emissions.api import app

client = TestClient(app)


def test_list_vehicles():
    resp = client.get("/vehicles")
    assert resp.status_code == 200
    body = resp.json()
    assert "Car" in body
    assert "Petrol" in body["Car"]


def test_trip_endpoint():
    resp = client.post("/trip", json={"vehicle": "Car", "fuel": "Petrol", "distance_km": 20})
    assert resp.status_code == 200
    body = resp.json()
    assert body["kg_co2e"] == pytest.approx(20 * 165 / 1000)


def test_trip_endpoint_invalid_combo_returns_422():
    resp = client.post("/trip", json={"vehicle": "Bus", "fuel": "Petrol", "distance_km": 10})
    assert resp.status_code == 422


def test_trip_endpoint_negative_distance_rejected_by_validation():
    resp = client.post("/trip", json={"vehicle": "Car", "fuel": "Petrol", "distance_km": -5})
    assert resp.status_code == 422


def test_annual_endpoint_default_period():
    resp = client.post("/annual", json={"vehicle": "Car", "fuel": "Electric", "distance_km": 10})
    assert resp.status_code == 200
    body = resp.json()
    assert body["annual_km"] == 10 * 365


def test_annual_endpoint_invalid_period():
    resp = client.post(
        "/annual",
        json={"vehicle": "Car", "fuel": "Electric", "distance_km": 10, "period": "fortnight"},
    )
    assert resp.status_code == 422


def test_fleet_reference_endpoint():
    resp = client.get("/fleet")
    assert resp.status_code == 200
    body = resp.json()
    assert "Cars & station wagons" in body


def test_fleet_trend_endpoint():
    resp = client.get("/fleet/trend")
    assert resp.status_code == 200
    body = resp.json()
    assert body[0]["year"] == 2015
    assert body[-1]["year"] == 2025


def test_fleet_estimate_endpoint():
    resp = client.get("/fleet/estimate")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_kilotonnes_co2e_per_year"] > 0
    assert len(body["segments"]) == 5


def test_grid_reference_endpoint():
    resp = client.get("/grid")
    assert resp.status_code == 200
    body = resp.json()
    assert body["grid_emission_factor_kgco2_per_kwh_by_year"]["2024"] == pytest.approx(0.402)
    assert "Natural Gas" in body["fuel_mix_2024_pct"]


def test_trip_endpoint_default_ev_factor():
    resp = client.post("/trip", json={"vehicle": "Car", "fuel": "Electric", "distance_km": 20})
    assert resp.status_code == 200
    body = resp.json()
    assert body["factor_gco2_per_km"] == pytest.approx(0.402 * 0.17 * 1000)


def test_trip_endpoint_custom_grid_factor_lowers_ev_emissions():
    default_resp = client.post("/trip", json={"vehicle": "Car", "fuel": "Electric", "distance_km": 20})
    clean_resp = client.post(
        "/trip",
        json={
            "vehicle": "Car",
            "fuel": "Electric",
            "distance_km": 20,
            "grid_factor_kgco2_per_kwh": 0.10,
        },
    )
    assert clean_resp.status_code == 200
    assert clean_resp.json()["kg_co2e"] < default_resp.json()["kg_co2e"]


def test_grid_default_sources_endpoint():
    resp = client.get("/grid/sources")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["sources"]) == 4
    assert body["blended_gef_kgco2_per_kwh"] == pytest.approx(0.402, abs=0.005)


def test_trip_endpoint_with_custom_grid_sources():
    default_resp = client.post("/trip", json={"vehicle": "Car", "fuel": "Electric", "distance_km": 20})
    resp = client.post(
        "/trip",
        json={
            "vehicle": "Car",
            "fuel": "Electric",
            "distance_km": 20,
            "grid_sources": [
                {"name": "Natural Gas", "share_pct": 50, "factor_kgco2_per_kwh": 0.4},
                {"name": "Imported Hydropower", "share_pct": 50, "factor_kgco2_per_kwh": 0.02},
            ],
        },
    )
    assert resp.status_code == 200
    assert resp.json()["kg_co2e"] < default_resp.json()["kg_co2e"]


def test_trip_endpoint_grid_factor_overrides_grid_sources_if_both_given():
    resp = client.post(
        "/trip",
        json={
            "vehicle": "Car",
            "fuel": "Electric",
            "distance_km": 20,
            "grid_factor_kgco2_per_kwh": 0.05,
            "grid_sources": [{"name": "Coal", "share_pct": 100, "factor_kgco2_per_kwh": 0.9}],
        },
    )
    assert resp.status_code == 200
    assert resp.json()["factor_gco2_per_km"] == pytest.approx(0.05 * 0.17 * 1000)


def test_trip_endpoint_includes_electricity_kwh():
    resp = client.post("/trip", json={"vehicle": "Car", "fuel": "Electric", "distance_km": 20})
    assert resp.status_code == 200
    assert resp.json()["electricity_kwh"] == pytest.approx(20 * 0.17)


def test_trip_endpoint_electricity_kwh_zero_for_petrol():
    resp = client.post("/trip", json={"vehicle": "Car", "fuel": "Petrol", "distance_km": 20})
    assert resp.status_code == 200
    assert resp.json()["electricity_kwh"] == 0.0


def test_annual_endpoint_includes_electricity_kwh_per_year():
    resp = client.post("/annual", json={"vehicle": "Car", "fuel": "Electric", "distance_km": 10})
    assert resp.status_code == 200
    assert resp.json()["electricity_kwh_per_year"] == pytest.approx(10 * 365 * 0.17)


def test_fleet_electricity_demand_endpoint_defaults():
    resp = client.get("/fleet/electricity-demand")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ev_population"] == 49_110
    assert body["annual_km_assumed"] == 17_500
    assert body["annual_gwh"] > 0


def test_fleet_electricity_demand_endpoint_with_overrides():
    resp = client.get("/fleet/electricity-demand", params={"ev_population": 100000, "annual_km": 20000})
    assert resp.status_code == 200
    body = resp.json()
    assert body["ev_population"] == 100000
    assert body["annual_km_assumed"] == 20000
    assert body["annual_kwh"] == pytest.approx(100000 * 20000 * 0.17)


def test_fleet_energy_endpoint():
    resp = client.get("/fleet/energy")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_ktoe"] > 0
    assert body["total_twh"] == pytest.approx(body["total_ktoe"] * 0.01163)
    assert body["combustion_ktoe"] + body["electricity_ktoe"] == pytest.approx(body["total_ktoe"])
