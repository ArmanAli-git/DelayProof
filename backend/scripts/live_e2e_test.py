#!/usr/bin/env python3
"""Live end-to-end test against the REAL RailRadar API and a REAL running backend.

The unit suite mocks RailRadar and uses an in-memory DB. This script does the opposite:
it drives the running backend, lets RailRadar decide the delay, issues certificates,
verifies them publicly, then INDEPENDENTLY re-fetches live status to prove the delay on
the issued certificate matches observed RailRadar timing.

Scenarios
  A  a journey RailRadar reports >=10 min late  -> certificate issued, status "verified"
     (never "demo_verified"), publicly valid, real PDF, delay matches RailRadar
  B  a journey RailRadar reports <10 min late   -> certificate issuance REFUSED (400)

Usage
  # backend must already be running with DEMO_MODE=False
  ../.venv/bin/python scripts/live_e2e_test.py
  ../.venv/bin/python scripts/live_e2e_test.py --trains 12301,12919 --api http://127.0.0.1:8000

Costs real RailRadar quota (~4-6 requests). The monthly balance is read from response
headers; the run aborts before starting if it is below --min-quota.
"""

from __future__ import annotations

import argparse
import math
import sys
from datetime import datetime
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parents[2]
ENV_PATH = REPO / "backend" / ".env"
RAILRADAR_BASE = "https://api.railradar.in"
DEFAULT_TRAINS = ["12301", "12919", "12309", "13005", "12281"]


# --------------------------------------------------------------------------- helpers

class Report:
    def __init__(self) -> None:
        self.passed = 0
        self.failed: list[str] = []

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        if ok:
            self.passed += 1
            print(f"  PASS  {name}" + (f"  {detail}" if detail else ""))
        else:
            self.failed.append(name)
            print(f"  FAIL  {name}" + (f"  {detail}" if detail else ""))
        return ok

    def section(self, title: str) -> None:
        print(f"\n{title}")


def load_api_key() -> str:
    """Read the RailRadar key from backend/.env. Never printed."""
    if not ENV_PATH.exists():
        sys.exit(f"missing {ENV_PATH}")
    for line in ENV_PATH.read_text().splitlines():
        line = line.strip()
        if line.startswith("RAILRADAR_API_KEY="):
            key = line.split("=", 1)[1].strip()
            if key and not key.startswith("your_"):
                return key
    sys.exit("no usable RAILRADAR_API_KEY in backend/.env")


def parse_instant(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def minutes_late(diff_seconds: float) -> int:
    """Mirrors the backend's rule: nearest minute, matching RailRadar's delayArrival."""
    return max(0, math.floor(diff_seconds / 60 + 0.5))


class RailRadar:
    """Thin live-status client that tracks quota from response headers."""

    def __init__(self, key: str) -> None:
        self._headers = {"Authorization": f"Bearer {key}"}
        self.calls = 0
        self.month: str | None = None
        self.minute: str | None = None

    @property
    def quota(self) -> str:
        return f"month={self.month} min={self.minute}"

    def live(self, number: str, journey_date: str) -> requests.Response:
        r = requests.get(
            f"{RAILRADAR_BASE}/v1/trains/{number}/live",
            headers=self._headers,
            params={"date": journey_date, "authoritative": "true"},
            timeout=25,
        )
        self.calls += 1
        self.month = r.headers.get("X-RateLimit-Remaining-Month")
        self.minute = r.headers.get("X-RateLimit-Remaining-Min")
        return r


def observed_stops(data: dict) -> list[dict]:
    """Route stops with an observed, parseable arrival — the only certifiable ones."""
    out = []
    for stop in data.get("route") or []:
        if stop.get("provenance") != "observed":
            continue
        sched_raw, actual_raw = stop.get("scheduledArrival"), stop.get("actualArrival")
        if not sched_raw or not actual_raw:
            continue
        try:
            sched, actual = parse_instant(sched_raw), parse_instant(actual_raw)
        except ValueError:
            continue
        out.append({
            "code": stop.get("stationCode"),
            "name": stop.get("stationName"),
            "seq": stop.get("sequence"),
            "status": stop.get("status"),
            "sched": sched,
            "actual": actual,
            # mirrors the backend's own arithmetic exactly
            "delay": minutes_late((actual - sched).total_seconds()),
            "railradar_delay": stop.get("delayArrival"),
        })
    return out


def describe(stop: dict) -> str:
    rr = stop["railradar_delay"]
    rr_txt = f", RailRadar reports {rr}" if rr is not None else ""
    return (f"seq {stop['seq']} {stop['code']} {str(stop['name'])[:20]:<20} "
            f"delay={stop['delay']} min{rr_txt}")


# ------------------------------------------------------------------------- discovery

def discover(rr: RailRadar, trains: list[str], min_quota: int) -> tuple[dict, list[dict]] | None:
    """Find a live train offering both a >=10 min stop and a <10 min stop."""
    print("DISCOVERY  (probing live trains, stopping at the first usable one)")
    for number in trains:
        if rr.month is not None and rr.month.isdigit() and int(rr.month) < min_quota:
            print(f"  aborting: monthly quota low ({rr.month} < {min_quota})")
            return None
        r = rr.live(number, datetime.now().strftime("%Y-%m-%d"))
        if r.status_code != 200:
            print(f"  train {number}: http {r.status_code} {r.text[:90]} — skip")
            continue
        data = r.json().get("data") or {}
        if not data.get("isLive"):
            print(f"  train {number}: not live (status={data.get('status')}) — skip")
            continue
        stops = [s for s in observed_stops(data) if s["status"] == "departed"]
        late = [s for s in stops if s["delay"] >= 10]
        ontime = [s for s in stops if s["delay"] < 10]
        print(f"  train {number} {str(data.get('trainName'))[:34]:<34} live, "
              f"{len(stops)} departed-observed stops, {len(late)} late / {len(ontime)} on-time")
        if not late:
            print("    no stop >=10 min late — try another train")
            continue
        late_stop = max(late, key=lambda s: s["delay"])
        ontime_stop = max(ontime, key=lambda s: s["delay"]) if ontime else None
        return data, [late_stop, ontime_stop] if ontime_stop else [late_stop]
    return None


# -------------------------------------------------------------------------- scenarios

def journey_for(data: dict, stop: dict) -> dict:
    """Build a check-delay payload whose destination is `stop`."""
    route_codes = [s.get("stationCode") for s in data.get("route") or []]
    earlier = [s for s in observed_stops(data) if s["status"] == "departed" and s["seq"] < stop["seq"]]
    source = earlier[-1]["code"] if earlier else (data.get("train", {}).get("source", {}) or {}).get("code")
    if not source or source == stop["code"]:
        source = next((c for c in route_codes if c and c != stop["code"]), None)
    return {
        "transport_type": "train",
        "transport_number": data["trainNumber"],
        "source": source,
        "destination": stop["code"],
        "journey_date": data["startDate"],
        "scheduled_arrival": stop["sched"].strftime("%H:%M"),
        "actual_arrival": stop["actual"].strftime("%H:%M"),
    }


def scenario_a(api: str, rr: RailRadar, data: dict, stop: dict, rep: Report) -> None:
    """Delayed journey -> verified certificate whose delay matches RailRadar."""
    rep.section(f"SCENARIO A — {stop['code']} reported {stop['delay']} min late: "
                f"must issue a VERIFIED certificate")
    payload = journey_for(data, stop)
    print(f"  journey: {payload['transport_number']} {payload['source']} -> {payload['destination']} "
          f"on {payload['journey_date']}")

    r = requests.post(f"{api}/api/check-delay", json=payload, timeout=40)
    if not rep.check("POST /api/check-delay -> 200", r.status_code == 200,
                     f"http {r.status_code} {'' if r.status_code == 200 else r.text[:160]}"):
        return
    check = r.json()
    delay_id = check.get("delay_id") or check.get("id")
    rep.check("delay record created", bool(delay_id), f"delay_id={delay_id}")
    rep.check("status is 'verified'", check.get("status") == "verified", str(check.get("status")))
    rep.check("delay_minutes >= 10", (check.get("delay_minutes") or 0) >= 10,
              str(check.get("delay_minutes")))

    r = requests.post(f"{api}/api/certificates", json={
        "delay_id": delay_id,
        "passenger_name": "Live E2E Test",
        "passenger_email": "live-e2e@example.com",
    }, timeout=40)
    if not rep.check("POST /api/certificates -> 201", r.status_code == 201,
                     f"http {r.status_code} {'' if r.status_code == 201 else r.text[:160]}"):
        return
    cert = r.json()
    cert_id = cert.get("certificate_id")
    rep.check("certificate_id assigned", bool(cert_id), str(cert_id))
    rep.check("status is 'verified' (NOT demo_verified)", cert.get("status") == "verified",
              str(cert.get("status")))

    r = requests.get(f"{api}/api/verify/{cert_id}", timeout=20)
    v = r.json() if r.status_code == 200 else {}
    rep.check("GET /api/verify -> 200", r.status_code == 200, f"http {r.status_code}")
    rep.check("public verification says valid", v.get("valid") is True, str(v.get("valid")))
    msg = str(v.get("message", ""))
    rep.check("verify message carries no DEMO/MOCK wording",
              "demo" not in msg.lower() and "mock" not in msg.lower(), msg[:90])

    r = requests.get(f"{api}/api/certificates/{cert_id}/pdf", timeout=40)
    rep.check("certificate PDF downloads as a real PDF",
              r.status_code == 200 and r.content[:5] == b"%PDF-",
              f"http {r.status_code}, {len(r.content)} bytes")

    # --- the point of the whole exercise: independent cross-check against RailRadar
    r = rr.live(data["trainNumber"], data["startDate"])
    if not rep.check("independent RailRadar re-fetch -> 200", r.status_code == 200,
                     f"http {r.status_code}"):
        return
    fresh = {s.get("stationCode"): s
             for s in ((r.json().get("data") or {}).get("route") or [])}
    stop_now = fresh.get(stop["code"])
    if not rep.check(f"destination {stop['code']} still on route", stop_now is not None):
        return
    sched, actual = parse_instant(stop_now["scheduledArrival"]), parse_instant(stop_now["actualArrival"])
    independent = minutes_late((actual - sched).total_seconds())
    rep.check("certificate delay_minutes == delay recomputed from RailRadar observed times",
              cert.get("delay_minutes") == independent,
              f"cert={cert.get('delay_minutes')} railradar={independent}")
    rep.check("certificate delay_minutes == delay seen during discovery",
              cert.get("delay_minutes") == stop["delay"],
              f"cert={cert.get('delay_minutes')} discovery={stop['delay']}")
    rr_field = stop_now.get("delayArrival")
    if rr_field is not None:
        rep.check("certificate delay_minutes == RailRadar's own delayArrival field",
                  cert.get("delay_minutes") == rr_field,
                  f"cert={cert.get('delay_minutes')} railradar={rr_field}")

    r = requests.get(f"{api}/api/delays/{delay_id}", timeout=20)
    if rep.check("GET /api/delays/{id} -> 200", r.status_code == 200, f"http {r.status_code}"):
        reason = str(r.json().get("reason") or "")
        rep.check("audit trail names the real provider, not the demo mock",
                  "RailRadar-Demo" not in reason and "demo_mode" not in reason,
                  reason[:110])


def scenario_b(api: str, rr: RailRadar, data: dict, stop: dict, rep: Report) -> None:
    """On-time journey -> must be refused. Proves the 10-minute gate is real."""
    rep.section(f"SCENARIO B — {stop['code']} reported {stop['delay']} min late: "
                f"must be REFUSED (eligibility gate)")
    before = len(requests.get(f"{api}/api/certificates", timeout=20).json())
    payload = journey_for(data, stop)
    r = requests.post(f"{api}/api/check-delay", json=payload, timeout=40)
    if not rep.check("POST /api/check-delay -> 200", r.status_code == 200,
                     f"http {r.status_code} {'' if r.status_code == 200 else r.text[:160]}"):
        return
    check = r.json()
    delay_id = check.get("delay_id") or check.get("id")
    rep.check("status is 'on_time' (below the 10-min gate)",
              check.get("status") == "on_time", str(check.get("status")))
    rep.check("delay_minutes < 10", (check.get("delay_minutes") or 0) < 10,
              str(check.get("delay_minutes")))

    r = requests.post(f"{api}/api/certificates", json={
        "delay_id": delay_id, "passenger_name": "Live E2E Test",
    }, timeout=30)
    rep.check("POST /api/certificates is REFUSED (400)", r.status_code == 400,
              f"http {r.status_code} {r.text[:160]}")

    after = len(requests.get(f"{api}/api/certificates", timeout=20).json())
    rep.check("no certificate was persisted for the on-time journey", after == before,
              f"certificates on file: {before} -> {after}")


# ------------------------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--trains", default=",".join(DEFAULT_TRAINS),
                    help="comma-separated train numbers to probe")
    ap.add_argument("--min-quota", type=int, default=20,
                    help="abort if the monthly RailRadar balance is below this")
    args = ap.parse_args()

    key = load_api_key()
    rr = RailRadar(key)
    rep = Report()

    try:
        h = requests.get(f"{args.api}/health", timeout=10).json()
    except requests.RequestException as e:
        sys.exit(f"backend at {args.api} unreachable: {e}\n"
                 f"start it with DEMO_MODE=False first")
    print("LIVE E2E TEST — real RailRadar API + running backend")
    print(f"  backend : {args.api} (status={h.get('status')}, database={h.get('database')})")
    if str(h.get("database")) != "connected":
        sys.exit("backend reports the database is not connected")

    found = discover(rr, [t.strip() for t in args.trains.split(",") if t.strip()], args.min_quota)
    if not found:
        print("\nNo live train with an observed >=10 min delay right now. "
              "RailRadar only certifies observed data, so this is expected off-peak — "
              "re-run later, or pass --trains with services known to be running.")
        return 1
    data, stops = found
    print(f"  chosen train: {data['trainNumber']} {data.get('trainName')} "
          f"(start {data.get('startDate')})")
    for s in stops:
        print(f"    {describe(s)}")
    print(f"  quota after discovery: {rr.quota}")

    scenario_a(args.api, rr, data, stops[0], rep)
    if len(stops) > 1:
        scenario_b(args.api, rr, data, stops[1], rep)
    else:
        print("\nSCENARIO B skipped — no on-time stop available on this train")

    print(f"\nRESULT: {rep.passed} passed, {len(rep.failed)} failed")
    if rep.failed:
        print("failed checks:")
        for name in rep.failed:
            print(f"  - {name}")
    print(f"RailRadar calls this run: {rr.calls} | quota remaining: {rr.quota}")
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())