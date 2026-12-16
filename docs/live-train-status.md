---
title: "Live Train Running Status API - Indian Railways | RailRadar Docs"
url: "https://railradar.in/docs/live-train-status?utm_source=chatgpt.com"
date: 2026-11-08
---

Live Train Running Status API - Indian Railways | RailRadar Docs
================================================================

Trains

Live Train Running Status
=========================

GET

/v1/trains/{number}/live

Try in Playground

Real-time live train running status, current telemetry location, delay in minutes, next halting station, platform updates, and diversion / cancellation status.

-   `date` is optional (defaults to the active run in Indian Standard Time). Any valid calendar date is accepted; a run that has not started returns `status: not-started`. For runs starting two or more days after today, `isLive` is `false` and `lastUpdatedAt` is omitted, unless the run is already cancelled.
-   `authoritative=true` forces an upstream fetch bypassing local caches.
-   `currentLocation` can include `segmentProgress` (0.0 to 1.0), `speedKmh` and `bearingDegrees` when the live source reports them.
-   `exceptions` lists cancellations, partial cancellations, diversions and reschedules for this run (empty array when there are none).

[Authorization](#authorization)Copy Anchor Link
-----------------------------------------------

`ApiKeyAuth`

header`Authorization``Bearer <token>`

Your API key. Provide via `Authorization: Bearer <key>`, `X-Api-Key` header, or `apiKey` query parameter.

[Path Parameters](#parameters-path)Copy Anchor Link
---------------------------------------------------

`number*`stringCopy Link

Train number, usually 5 digits (e.g. `12002`, `12919`, `12952`). A few services use other identifiers such as `150131` or `7-SPL 1` (URL-encode the space). Up to 20 letters, digits, spaces, `-`, `_` or `/`; case-insensitive. An unknown number returns `404 TRAIN_NOT_FOUND`; a longer value or one with other characters returns `400 VALIDATION_ERROR`.

Match`^[0-9A-Za-z\s_/-]+$`

Length`1 <= length <= 20`

[Query Parameters](#parameters-query)Copy Anchor Link
-----------------------------------------------------

`date?`stringCopy Link

Journey start date (YYYY-MM-DD). Omit to auto-detect the current run. Dates more than 30 days before today (IST) return `403 HISTORICAL_NOT_INCLUDED`.

Format`date`

`authoritative?`booleanCopy Link

Bypass cache and force upstream live telemetry fetch. Default: `false`

Default`false`

Value in`true``false`

`haltsOnly?`booleanCopy Link

Return only halting stops in the live route array. Default: `false`

Default`false`

Value in`true``false`

`geometry?`booleanCopy Link

Include full route track geometry. Default: `false`

Default`false`

Value in`true``false`

`format?`stringCopy Link

Geometry format when `geometry=true`. Default: `geojson`

Default`"geojson"`

Value in`"geojson"``"polyline"``"coordinates"`

`includeCoordinates?`booleanCopy Link

Include station GPS coordinates in route stops array. Default: `false`

Default`false`

Value in`true``false`

`lang?`stringCopy Link

Language code for station and train names (e.g. `hi`, `mr`, `gu`, `ta`, `bn`). Defaults to English. Unsupported values are ignored (English). When `lang` is absent, the `Accept-Language` header is used.

Default`"en"`

Value in`"en"``"hi"``"mr"``"gu"``"bn"``"ta"``"te"``"kn"``"ml"``"pa"`

[Response Body](#response-body)Copy Anchor Link
-----------------------------------------------

200400401403404429500503

Live train tracking data

`application/json`

1.  response

1.  response
2.  …

TypeScript

`success*`booleanCopy Link

`data*`LiveTrainDataCopy Link

`meta*`MetaCopy Link

Response metadata present on every response envelope

Example Request

cURLCopy Text

    curl -X GET 'https://api.railradar.in/v1/trains/12919/live' \
      -H 'Authorization: Bearer YOUR_RAILRADAR_API_KEY'

Example ResponseSchema200Copy Text

    {
      "success": true,
      "data": {
        "trainNumber": "12919",
        "trainName": "Malwa SF Express",
        "startDate": "2026-11-02",
        "lastUpdatedAt": "2026-11-02T14:01:51+05:30",
        "status": "running",
        "train": {
          "number": "12919",
          "name": "Malwa SF Express",
          "type": "Superfast Express",
          "category": "Express",
          "source": {
            "code": "DADN",
            "name": "Dr. Ambedkar Nagar",
            "lat": 22.55514,
            "lng": 75.77084
          },
          "destination": {
            "code": "SVDK",
            "name": "Shri Mata Vaishno Devi Katra",
            "lat": 32.98204,
            "lng": 74.93541
          },
          "runDays": [
            "mon",
            "tue",
            "wed",
            "thu",
            "fri",
            "sat",
            "sun"
          ],
          "distance": 1639.3,
          "duration": 1720,
          "avgSpeed": 57.2,
          "maxSpeed": 105.2,
          "totalHalts": 49,
          "returnTrain": "12920",
          "coachPosition": "ENG-SLRD-GEN-GEN-S6-S5-S4-S3-S2-S1-PC-M2-M1-B4-B3-B2-B1-A2-A1-H1-GEN-GEN-LPR"
        },
        "isLive": true,
        "trackingMode": "real-time",
        "previousHalt": {
          "stationCode": "DWX",
          "stationName": "Dewas",
          "sequence": 13,
          "distance": 59.9
        },
        "nextHalt": {
          "stationCode": "MKC",
          "stationName": "Maksi Jn",
          "sequence": 24,
          "distance": 141.8
        },
        "delayMinutes": 4,
        "currentLocation": {
          "stationCode": "UJN",
          "stationName": "Ujjain Jn",
          "sequence": 19,
          "status": "at-station",
          "isHalt": true,
          "distanceFromOriginKm": 100.6,
          "distanceFromLastStationKm": 0,
          "speedKmh": 0,
          "delayMinutes": 4
        },
        "route": [
          {
            "sequence": 1,
            "stationCode": "DADN",
            "stationName": "Dr. Ambedkar Nagar",
            "isHalt": true,
            "status": "departed",
            "coachPosition": "ENG-SLRD-GEN-GEN-S6-S5-S4-S3-S2-S1-PC-M2-M1-B4-B3-B2-B1-A2-A1-H1-GEN-GEN-LPR",
            "scheduledDeparture": "2026-11-02T11:50:00+05:30",
            "departureDay": 1,
            "actualDeparture": "2026-11-02T11:57:54+05:30",
            "provenance": "observed",
            "delayDeparture": 8,
            "platform": "1",
            "distance": 0,
            "speedToNextStationKmph": 84.4
          },
          {
            "sequence": 2,
            "stationCode": "HKH",
            "stationName": "Haranya Kheri",
            "isHalt": false,
            "status": "departed",
            "coachPosition": "ENG-SLRD-GEN-GEN-S6-S5-S4-S3-S2-S1-PC-M2-M1-B4-B3-B2-B1-A2-A1-H1-GEN-GEN-LPR",
            "scheduledArrival": "2026-11-02T11:52:00+05:30",
            "arrivalDay": 1,
            "scheduledDeparture": "2026-11-02T11:52:00+05:30",
            "departureDay": 1,
            "distance": 3.4,
            "speedToNextStationKmph": 84.4
          },
          {
            "sequence": 3,
            "stationCode": "RAU",
            "stationName": "Rau",
            "isHalt": false,
            "status": "departed",
            "coachPosition": "ENG-SLRD-GEN-GEN-S6-S5-S4-S3-S2-S1-PC-M2-M1-B4-B3-B2-B1-A2-A1-H1-GEN-GEN-LPR",
            "scheduledArrival": "2026-11-02T11:57:00+05:30",
            "arrivalDay": 1,
            "scheduledDeparture": "2026-11-02T11:57:00+05:30",
            "departureDay": 1,
            "distance": 9.6,
            "speedToNextStationKmph": 84.4
          }
        ],
        "exceptions": []
      },
      "meta": {
        "traceId": "550e8400-e29b-41d4-a716-446655440000",
        "timestamp": "2026-11-02T14:02:28+05:30",
        "executionTime": 21,
        "source": "hybrid"
      }
    }

[

Changelog

Previous Page

](/docs/changelog)[

Schedule

Next Page

](/docs/get-train-details)