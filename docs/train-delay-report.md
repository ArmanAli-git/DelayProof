---
title: "Average Delay & Punctuality Report API - Indian Railways | RailRadar Docs"
url: "https://railradar.in/docs/train-delay-report?utm_source=chatgpt.com"
date: 2026-11-08
---

Average Delay & Punctuality Report API - Indian Railways | RailRadar Docs
=========================================================================

Trains

Average Delay & Punctuality Report
==================================

GET

/v1/trains/{number}/delay

Try in Playground

Returns the station-by-station historical average arrival and departure delay profile for a train across scheduled halting stops.

-   Train and halting station names are resolved from RailRadar server database with full `?lang` localization support.
-   If a train has no historical performance data (e.g. Mumbai suburban EMU local train or newly introduced service), returns empty `route: []` with an explanatory `message` and `meta.source: database`. Otherwise `meta.source` is `external`.
-   Results are cached for up to 12 hours.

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

`lang?`stringCopy Link

Language code for station and train names (e.g. `hi`, `mr`, `gu`, `ta`, `bn`). Defaults to English. Unsupported values are ignored (English). When `lang` is absent, the `Accept-Language` header is used.

Default`"en"`

Value in`"en"``"hi"``"mr"``"gu"``"bn"``"ta"``"te"``"kn"``"ml"``"pa"`

[Response Body](#response-body)Copy Anchor Link
-----------------------------------------------

200400401403404429500503

Train average delay profile and punctuality statistics

`application/json`

1.  response

1.  response
2.  …

TypeScript

`success*`booleanCopy Link

`data*`TrainAverageDelayDataCopy Link

`meta*`MetaCopy Link

Response metadata present on every response envelope

Example Request

cURLCopy Text

    curl -X GET 'https://api.railradar.in/v1/trains/12002/delay' \
      -H 'Authorization: Bearer YOUR_RAILRADAR_API_KEY'

Example ResponseSchema200Copy Text

    {
      "success": true,
      "data": {
        "trainNumber": "12002",
        "trainName": "New Delhi - Rani Kamlapati Shatabdi Express",
        "source": {
          "code": "NDLS",
          "name": "New Delhi"
        },
        "destination": {
          "code": "RKMP",
          "name": "Rani Kamalapati"
        },
        "sourceStation": {
          "code": "NDLS",
          "name": "New Delhi"
        },
        "destinationStation": {
          "code": "RKMP",
          "name": "Rani Kamalapati"
        },
        "summary": {
          "averageArrivalDelayMinutes": 24,
          "averageDepartureDelayMinutes": 23,
          "punctualityPercentage": 9.1,
          "maxDelayStation": {
            "stationCode": "BPL",
            "stationName": "Bhopal Jn",
            "delayMinutes": 47
          }
        },
        "route": [
          {
            "sequence": 1,
            "stationCode": "NDLS",
            "stationName": "New Delhi",
            "day": 1,
            "delayArrival": 0,
            "delayDeparture": 0,
            "arrivalDelayMinutes": 0,
            "departureDelayMinutes": 0,
            "scheduledDeparture": "06:00"
          },
          {
            "sequence": 2,
            "stationCode": "MTJ",
            "stationName": "Mathura Jn",
            "day": 1,
            "delayArrival": 17,
            "delayDeparture": 20,
            "arrivalDelayMinutes": 17,
            "departureDelayMinutes": 20,
            "scheduledArrival": "07:19",
            "scheduledDeparture": "07:20"
          }
        ]
      },
      "meta": {
        "traceId": "7e28df9a-09bb-4c28-98e8-d1a12e2c8821",
        "timestamp": "2026-11-02T14:02:33+05:30",
        "executionTime": 12,
        "source": "external"
      }
    }

[

Trains Between Stations

Previous Page

](/docs/trains-between-stations)[

Route Geometry

Next Page

](/docs/train-route-geometry)