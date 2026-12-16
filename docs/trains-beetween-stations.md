---
title: "Trains Between Stations API - Indian Railways | RailRadar Docs"
url: "https://railradar.in/docs/trains-between-stations?utm_source=chatgpt.com"
date: 2026-11-08
---

Trains Between Stations API - Indian Railways | RailRadar Docs
==============================================================

Trains

Trains Between Stations
=======================

GET

/v1/trains/between/{from}/{to}

Try in Playground

Find all trains running between two stations, with optional travel date filtering, city-wide station grouping, and live departure status.

**Date filtering (`date` param):** Filters by the date the train is at the `from` station.

**Type & Category filtering (`type` & `category` params):** Filter by train type (`vande-bharat`, `rajdhani`, `shatabdi`, `duronto`, `garib-rath`, `superfast`, `express`, `passenger`, `local`, `special`) or by category (`Premium`, `Express`, `Passenger`, `Special`, `Local`). Both are case-insensitive. A `type` value outside that list returns `400 VALIDATION_ERROR`; a `category` value that matches no category returns an empty list.

**Unknown stations:** station codes are case-insensitive. An unknown station code returns `404 STATION_NOT_FOUND`; two valid stations with no direct train return `200` with `count: 0`. The same station for `from` and `to` returns `400 VALIDATION_ERROR`.

**Live status (`live` param):**

-   `live=false` (default) — static timetable search (<5ms).
-   `live=true` — enriches each train with a `live` object describing its status at the `from` station for its current run.

[Authorization](#authorization)Copy Anchor Link
-----------------------------------------------

`ApiKeyAuth`

header`Authorization``Bearer <token>`

Your API key. Provide via `Authorization: Bearer <key>`, `X-Api-Key` header, or `apiKey` query parameter.

[Path Parameters](#parameters-path)Copy Anchor Link
---------------------------------------------------

`from*`stringCopy Link

Source station code, 1–10 characters (e.g. `NDLS`, `INDB`, `MMCT`)

Length`1 <= length <= 10`

`to*`stringCopy Link

Destination station code, 1–10 characters (e.g. `AGC`, `SVDK`, `HWH`)

Length`1 <= length <= 10`

[Query Parameters](#parameters-query)Copy Anchor Link
-----------------------------------------------------

`date?`stringCopy Link

Filter trains by date at the `from` station (YYYY-MM-DD). An impossible date such as `2026-02-30` returns `400 VALIDATION_ERROR`.

Format`date`

`type?`stringCopy Link

Filter trains by type, case-insensitive: `vande-bharat` (Vande Bharat Express and Sleeper), `rajdhani` (Rajdhani Express), `shatabdi` (Shatabdi and Jan Shatabdi Express), `duronto` (Duronto Express), `garib-rath` (Garib Rath Express), `superfast` (Superfast Express), `express` (Express category, Superfast Express, Mail/Express), `passenger` (Passenger type or category), `local` (Local category, EMU, MEMU, DMU, Suburban) or `special` (Special category). Any other value returns `400 VALIDATION_ERROR`. Omit for all.

Value in`"vande-bharat"``"rajdhani"``"shatabdi"``"duronto"``"garib-rath"``"superfast"``"express"``"passenger"``"local"``"special"`

`category?`stringCopy Link

Filter trains by category, case-insensitive. The categories are those of /v1/lookup/trains/categories: `Premium`, `Express`, `Passenger`, `Special`, `Local`. Other values return an empty list. Omit for all.

Value in`"Premium"``"Express"``"Passenger"``"Special"``"Local"`

`byCity?`booleanCopy Link

Expand search to all stations in source and destination metropolitan areas. Default: `false`.

Default`false`

Value in`true``false`

`live?`booleanCopy Link

Enrich each train with live status at the `from` station. Default: `false`.

Default`false`

Value in`true``false`

`lang?`stringCopy Link

Language code for station and train names (e.g. `hi`, `mr`, `gu`, `ta`, `bn`). Defaults to English. Unsupported values are ignored (English). When `lang` is absent, the `Accept-Language` header is used.

Default`"en"`

Value in`"en"``"hi"``"mr"``"gu"``"bn"``"ta"``"te"``"kn"``"ml"``"pa"`

[Response Body](#response-body)Copy Anchor Link
-----------------------------------------------

200400401403404429500503

List of trains between stations

`application/json`

1.  response

1.  response
2.  …

TypeScript

`success*`booleanCopy Link

`data*`TrainsBetweenDataCopy Link

`meta*`MetaCopy Link

Response metadata present on every response envelope

Example Request

cURLCopy Text

    curl -X GET 'https://api.railradar.in/v1/trains/between/UJN/INDB?date=2026-11-09' \
      -H 'Authorization: Bearer YOUR_RAILRADAR_API_KEY'

Example ResponseSchema200Copy Text

    {
      "success": true,
      "data": {
        "from": {
          "code": "UJN",
          "name": "Ujjain Jn"
        },
        "to": {
          "code": "INDB",
          "name": "Indore Jn"
        },
        "trains": [
          {
            "train": {
              "number": "19304",
              "name": "Bhopal - Indore Express",
              "type": "Mail/Express",
              "runDays": [
                "mon",
                "tue",
                "wed",
                "thu",
                "fri",
                "sat",
                "sun"
              ],
              "runningDaysBitmap": 127
            },
            "from": {
              "code": "UJN",
              "name": "Ujjain Jn",
              "city": "Ujjain",
              "departure": "03:05",
              "day": 2,
              "sequence": 25
            },
            "to": {
              "code": "INDB",
              "name": "Indore Jn",
              "city": "Indore",
              "arrival": "04:45",
              "day": 2,
              "sequence": 37
            },
            "distance": 79.4,
            "duration": 100,
            "totalHaltsBetween": 1
          }
        ],
        "count": 24
      },
      "meta": {
        "traceId": "550e8400-e29b-41d4-a716-446655440000",
        "timestamp": "2026-11-02T14:02:27+05:30",
        "executionTime": 5,
        "source": "database"
      }
    }

[

Schedule

Previous Page

](/docs/get-train-details)[

Delay Report

Next Page

](/docs/train-delay-report)