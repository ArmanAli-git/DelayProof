"""Strict RailRadar live-run client for journey-specific delay verification."""

import logging
import os
from datetime import datetime, timezone
from typing import Any

import requests

logger = logging.getLogger(__name__)

RAILRADAR_BASE_URL = "https://api.railradar.in"
LIVE_ENDPOINT = "/v1/trains/{train_number}/live"
REQUEST_TIMEOUT_SECONDS = 10


class RailRadarError(Exception):
    """A classified failure that is safe to expose through the API."""

    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def _parse_offset_timestamp(value: Any) -> datetime | None:
    """Parse only an ISO-8601 time that includes an explicit UTC offset."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _unverifiable(code: str, message: str) -> RailRadarError:
    return RailRadarError(422, code, message)


def get_journey_timing(
    train_number: str,
    journey_date: str,
    source_station_code: str,
    destination_station_code: str,
) -> dict[str, Any]:
    """
    Return auditable, observed destination arrival evidence for one exact train run.

    The result is fail-closed. The API must confirm the requested train number and
    journey start date, report ``isLive: true``, contain both requested station
    codes, and expose offset-aware scheduled and actual destination arrivals with
    ``provenance: "observed"``. Estimated, scheduled-only, or malformed timing
    data raises a 422 journey-not-verifiable error rather than being used.
    """
    api_key = os.getenv("RAILRADAR_API_KEY")
    demo_mode = os.getenv("DEMO_MODE", "False").lower() in ("true", "1", "t")

    # 1. Prioritize Demo Mode: Immediately return mock data if enabled
    if demo_mode:
        now_iso = datetime.now(timezone.utc).isoformat()
        sched_iso = f"{journey_date}T10:00:00+05:30"
        actual_iso = f"{journey_date}T10:45:00+05:30"
        return {
            "scheduled_arrival": sched_iso,
            "actual_arrival": actual_iso,
            "audit": {
                "schema_version": 1,
                "provider": "RailRadar-Demo",
                "demo_mode": True,
                "endpoint": LIVE_ENDPOINT,
                "request": {
                    "train_number": train_number,
                    "journey_date": journey_date,
                    "source_station_code": source_station_code,
                    "destination_station_code": destination_station_code,
                    "authoritative": True,
                },
                "response": {
                    "train_number": train_number,
                    "start_date": journey_date,
                    "is_live": True,
                    "status": "ARRIVED",
                    "destination_stop": {
                        "station_code": destination_station_code,
                        "status": "ARRIVED",
                        "provenance": "demo_mock",
                        "scheduled_arrival": sched_iso,
                        "actual_arrival": actual_iso,
                    },
                },
                "verified_at": now_iso,
            },
        }

    # 2. Live Mode Validation: Fail safely if key is missing or is a placeholder
    if not api_key or api_key.startswith("your_") or api_key == "your_railradar_api_key_here":
        raise RailRadarError(503, "railradar_not_configured", "Live train verification is not configured.")

    try:
        response = requests.get(
            f"{RAILRADAR_BASE_URL}{LIVE_ENDPOINT.format(train_number=train_number)}",
            params={"date": journey_date, "authoritative": "true"},
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.Timeout as exc:
        raise RailRadarError(504, "railradar_timeout", "Live train verification timed out. Please try again later.") from exc
    except requests.RequestException as exc:
        logger.warning("RailRadar request failed for %s: %s", train_number, exc)
        raise RailRadarError(503, "railradar_unavailable", "Live train verification is temporarily unavailable. Please try again later.") from exc

    if response.status_code in {400, 403, 404}:
        raise _unverifiable("journey_not_verifiable", "The requested train journey cannot be verified from live RailRadar data.")
    if response.status_code in {401, 429} or response.status_code >= 500:
        raise RailRadarError(503, "railradar_unavailable", "Live train verification is temporarily unavailable. Please try again later.")
    if not response.ok:
        logger.warning("Unexpected RailRadar HTTP status %s for %s", response.status_code, train_number)
        raise RailRadarError(502, "railradar_unexpected_response", "Live train verification returned an unexpected response.")

    try:
        envelope = response.json()
    except ValueError as exc:
        raise RailRadarError(502, "railradar_unexpected_response", "Live train verification returned an unexpected response.") from exc

    if not isinstance(envelope, dict) or envelope.get("success") is not True or not isinstance(envelope.get("data"), dict):
        raise RailRadarError(502, "railradar_unexpected_response", "Live train verification returned an unexpected response.")
    data = envelope["data"]

    if data.get("trainNumber") != train_number or data.get("startDate") != journey_date:
        raise _unverifiable("journey_not_verifiable", "The requested train journey cannot be verified from live RailRadar data.")
    if data.get("isLive") is not True:
        raise _unverifiable("journey_not_live", "The requested train journey is not currently live and cannot be verified.")

    route = data.get("route")
    if not isinstance(route, list):
        raise RailRadarError(502, "railradar_unexpected_response", "Live train verification returned an unexpected response.")
    source_stop = next((stop for stop in route if isinstance(stop, dict) and stop.get("stationCode") == source_station_code), None)
    destination_stop = next((stop for stop in route if isinstance(stop, dict) and stop.get("stationCode") == destination_station_code), None)
    if source_stop is None or destination_stop is None:
        raise _unverifiable("station_not_on_route", "The requested station codes are not part of this live train journey.")

    scheduled_arrival = destination_stop.get("scheduledArrival")
    actual_arrival = destination_stop.get("actualArrival")
    if destination_stop.get("provenance") != "observed" or not _parse_offset_timestamp(scheduled_arrival) or not _parse_offset_timestamp(actual_arrival):
        raise _unverifiable("arrival_not_observed", "An observed arrival time is not available for this journey.")

    meta = envelope.get("meta") if isinstance(envelope.get("meta"), dict) else {}
    return {
        "scheduled_arrival": scheduled_arrival,
        "actual_arrival": actual_arrival,
        "audit": {
            "schema_version": 1,
            "provider": "RailRadar",
            "endpoint": LIVE_ENDPOINT,
            "request": {
                "train_number": train_number,
                "journey_date": journey_date,
                "source_station_code": source_station_code,
                "destination_station_code": destination_station_code,
                "authoritative": True,
            },
            "response": {
                "train_number": data["trainNumber"],
                "start_date": data["startDate"],
                "is_live": data["isLive"],
                "status": data.get("status"),
                "last_updated_at": data.get("lastUpdatedAt"),
                "destination_stop": {
                    "station_code": destination_stop["stationCode"],
                    "status": destination_stop.get("status"),
                    "provenance": destination_stop["provenance"],
                    "scheduled_arrival": scheduled_arrival,
                    "actual_arrival": actual_arrival,
                    "arrival_day": destination_stop.get("arrivalDay"),
                },
                "meta": {"trace_id": meta.get("traceId"), "timestamp": meta.get("timestamp"), "source": meta.get("source")},
            },
            "verified_at": datetime.now(timezone.utc).isoformat(),
        },
    }
