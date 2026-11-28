# MTA Bus Time JSON API

The Flask service exposes read-only JSON endpoints for the existing MTA Bus Time data functions. The Discord bot commands continue to use the same functions and are unchanged.

Base URL:

`https://mta-bus-time-info.onrender.com`

## Endpoints

All endpoints use HTTP `GET` and return JSON.

| Endpoint | Description |
| --- | --- |
| `/api` | API name, version, and endpoint list |
| `/api/bus/<route>` | Live vehicles and service alerts for a route |
| `/api/bus-number/<number>` | Fleet number details and live trip progress |
| `/api/station/<stop_id>` | Stop name and live arrival estimates |
| `/api/route-stops/<route>` | GTFS stop patterns for a route |

### Examples

```text
GET /api/bus/Q44
GET /api/bus-number/8052
GET /api/station/500003
GET /api/route-stops/Q44
```

### Response shapes

Route lookup:

```json
{
  "route": "Q44",
  "vehicles": [
    {
      "proximity": " approaching",
      "vehicle": "MTA NYCT_8052",
      "destination": "JAMAICA",
      "stop": "Main St/...",
      "direction_ref": "0",
      "status": "approaching",
      "service": "local"
    }
  ],
  "alerts": null
}
```

Station lookup:

```json
{
  "stop_id": "500003",
  "name": "Example Stop",
  "arrivals": [
    {
      "route": "Q44",
      "destination": "JAMAICA",
      "status": "in 3 mins",
      "service": "local",
      "vehicle": "MTA NYCT_8052"
    }
  ]
}
```

The exact vehicle, arrival, alert, and route-pattern values depend on the live MTA response. Empty arrays mean no matching live data was returned. An `alerts` value of `null` means alert data was unavailable for that lookup.

## Errors

Errors are JSON objects with an `error` code and a human-readable `message`.

- `400`: invalid route, stop ID, or fleet number.
- `502`: an unexpected upstream/data error.
- `503`: the service is starting, the MTA API key is not configured, or the lookup is unavailable.
- `504`: the lookup exceeded the request timeout.

## Companion app guidance

- Keep the MTA API key on the hosted service; the Windows companion must never need it.
- Poll live vehicle/arrival endpoints at a reasonable interval (around 20–30 seconds), not continuously.
- Use `/api/route-stops/<route>` for route geometry/stop patterns and cache the result in the companion.
- The API is read-only; it does not expose Discord bot controls or write operations.
