"""Tests for the Indian Railways stations database and search/validation endpoints."""

import pytest
from tests.conftest import client


def test_get_all_stations():
    response = client.get("/api/stations")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 10
    # Verify structure of station record
    station = data[0]
    assert "code" in station
    assert "name" in station
    assert "city" in station
    assert "state" in station


def test_search_stations_by_code():
    response = client.get("/api/stations?q=NDLS")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert any(s["code"] == "NDLS" for s in data)


def test_search_stations_by_name():
    response = client.get("/api/stations?q=Howrah")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert any(s["code"] == "HWH" for s in data)


def test_search_stations_case_insensitive():
    response = client.get("/api/stations?q=sealdah")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert any(s["code"] == "SDAH" for s in data)


def test_search_stations_no_results():
    response = client.get("/api/stations?q=NONEXISTENTSTATION999")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 0


def test_validate_station_valid():
    response = client.get("/api/stations/validate/HWH")
    assert response.status_code == 200
    data = response.json()
    assert data["valid"] is True
    assert data["station"]["code"] == "HWH"


def test_validate_station_invalid():
    response = client.get("/api/stations/validate/ZZZ999")
    assert response.status_code == 404
    data = response.json()
    assert "not found" in data["detail"].lower()


def test_search_stations_by_city():
    response = client.get("/api/stations?q=Kolkata")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert any(s["city"].lower() == "kolkata" for s in data)


def test_search_stations_whitespace_query():
    response = client.get("/api/stations?q=   ")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 10


def test_validate_station_lowercase_code():
    response = client.get("/api/stations/validate/hwh")
    assert response.status_code == 200
    data = response.json()
    assert data["valid"] is True
    assert data["station"]["code"] == "HWH"


def test_load_stations_helper():
    from app.routes.stations import load_stations
    stations = load_stations()
    assert isinstance(stations, list)
    assert len(stations) > 0
    assert any(s["code"] == "NDLS" for s in stations)

