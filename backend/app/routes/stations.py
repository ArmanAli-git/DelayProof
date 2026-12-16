import json
import logging
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Query, HTTPException, status
from pydantic import BaseModel

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/stations", tags=["Stations"])

class Station(BaseModel):
    code: str
    name: str
    city: str
    state: str

# Load stations from JSON dataset on startup
STATIONS_FILE = Path(__file__).resolve().parent.parent / "data" / "stations.json"

def load_stations() -> List[dict]:
    try:
        if STATIONS_FILE.exists():
            with open(STATIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load stations dataset: {e}")
    return [
        {"code": "HWH", "name": "Howrah Junction", "city": "Howrah", "state": "West Bengal"},
        {"code": "SDAH", "name": "Sealdah", "city": "Kolkata", "state": "West Bengal"},
        {"code": "NDLS", "name": "New Delhi", "city": "New Delhi", "state": "Delhi"},
        {"code": "DDJ", "name": "Dum Dum", "city": "Kolkata", "state": "West Bengal"},
        {"code": "BWN", "name": "Barddhaman Junction", "city": "Barddhaman", "state": "West Bengal"},
        {"code": "KYN", "name": "Kalyan Junction", "city": "Kalyan", "state": "Maharashtra"},
    ]

_STATIONS_CACHE = load_stations()


@router.get("", response_model=List[Station], summary="List or search Indian Railway stations")
def get_stations(q: Optional[str] = Query(None, description="Search query by station name or code")):
    """
    Retrieve Indian Railway stations, optionally filtered by query string `q`.
    Matches case-insensitively against station code, name, or city.
    """
    stations = _STATIONS_CACHE
    if not q or not q.strip():
        return stations

    query = q.strip().lower()
    filtered = [
        s for s in stations
        if query in s["code"].lower() or query in s["name"].lower() or query in s["city"].lower()
    ]
    return filtered


@router.get("/validate/{code}", summary="Validate if a station code exists")
def validate_station(code: str):
    """
    Validate whether a given station code exists in the database.
    """
    if not code:
        raise HTTPException(status_code=400, detail="Station code cannot be empty.")

    clean_code = code.strip().upper()
    match = next((s for s in _STATIONS_CACHE if s["code"] == clean_code), None)
    if not match:
        raise HTTPException(status_code=404, detail=f"Station code '{clean_code}' not found in database.")
    return {"valid": True, "station": match}
