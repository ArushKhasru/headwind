# Headwind

Truck routes checked against the weather they will meet.

A dispatcher enters a trip. Headwind finds three truck routes, works out when the truck reaches each checkpoint, reads the forecast for that place at that hour, rates the risk, and recommends a route. The recommendation always names the rule that decided it.

- **App:** https://headwind-1.vercel.app
- **API health check:** https://spotter-truck-routing-qiv3.onrender.com/api/health/
- **Walkthrough:** https://www.loom.com/share/b299839ef25944359df79d48ff9ceba6
> **Cold start:** the API runs on Render's free tier, which sleeps after 15 minutes without traffic. The first plan after a quiet spell can take up to a minute while it wakes, and the app says so after 6 seconds. After that, a short trip takes about 2 seconds and a coast-to-coast trip 10–20 seconds.

## What it does

**You enter:**
- origin and destination, searched with TomTom (US and Canada);
- departure date and time, up to 7 days ahead;
- load weight, 0–80,000 lb;
- how often to check the weather: every 10, 25 or 50 miles.

**You get:**
- **Three truck routes**, on the map and in a timetable. Each shows its time, its miles, its miles at No Travel, Severe and High, and its average risk.
- **A recommendation**, such as "Take Route A", with its reason. For example: "Route C has the fewest Severe miles: 0 mi vs 25 mi on Route A."
- **Every checkpoint's details:** arrival time, wind, rain, snow and risk level, on the map and in a list.
- **Two hour-by-hour views:** a train graph (miles against hours) and forecast shading along the corridor, for 0–48 hours after departure. One hour slider drives both, plus a truck marker on each route. The plan already contains all 49 hours, so the slider never waits on the network.

## How it works

1. **Routes.** TomTom truck routing with live traffic and the departure time. The vehicle weight sent is the load plus 35,000 lb, an assumed empty tractor-trailer. TomTom is asked for two alternatives. If it returns fewer than three distinct routes, the planner also routes through a point on each side of the straight line and keeps any detour that follows different roads.
2. **Checkpoints.** A point every 10, 25 or 50 miles along each route, plus the start and the end.
3. **Arrival time (ETA).** The departure time plus the route's travel time, spread evenly over its length.
4. **Weather.** Open-Meteo hourly forecasts, up to 10 days ahead:
   - variables: sustained wind at 10 m, gusts, rain plus showers, and snowfall;
   - each checkpoint uses the forecast hour nearest its ETA;
   - locations snap to a 0.1° grid (about 7 miles), so nearby checkpoints share one forecast;
   - forecasts are cached for 30 minutes.
5. **Risk.** Each checkpoint gets a level from the rules below.
6. **Route summary.**
   - Each checkpoint stands for the road halfway to its neighbours, so the miles per level add up to the route's length.
   - Average risk is the mile-weighted mean of the levels, scored 0 (Low) to 4 (No Travel).
7. **Recommendation.** Routes are sorted by:
   1. fewest No Travel miles;
   2. fewest Severe miles;
   3. fewest High miles;
   4. lowest average risk;
   5. shortest time.

   The first rule that separates the top two routes is the reason shown.
8. **Forecast shading.** About 160 grid points within 30 miles of any route, each rated for every hour from 0 to 48 after departure.

## Risk rules

These thresholds come from the assessment brief:

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind (mph) | < 25 | 25–34 | 35–44 | 45–54 | ≥ 55 |
| Rain (in/hr) | < 0.10 | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | > 1.00 |
| Snow (in/hr) | < 0.5 | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | > 3.0 |

Load rules, which can only raise the wind level:
- 55 mph or more: No Travel for any load.
- 45–54 mph with more than 30,000 lb: No Travel.
- 35–44 mph with more than 40,000 lb: Severe.

How I read what the brief leaves open:
- **Combining conditions:** a checkpoint takes the worst of its wind (after the load rules), rain and snow levels.
- **Shared boundaries:** each band starts at its lower number. So a value that appears in two bands, such as rain 0.25 or snow 1.0, takes the worse level.
- **No Travel for rain and snow** starts strictly above the top number, as written. Rain of 1.00 in/hr is Severe; 1.01 is No Travel.
- **Wind between whole numbers** belongs to the lower band: 34.6 mph is Moderate.
- **Load limits are strict:** exactly 30,000 lb doesn't trigger the rule.
- **Wind means the sustained 10 m wind.** Gusts are shown but not scored.
- **Rain** is Open-Meteo's rain plus showers.
- **Missing forecasts:**
  - A checkpoint with a missing forecast is **Unrated**, shown hatched, never folded into Low.
  - A route with an unrated checkpoint is still shown but left out of the ranking.
  - Exception: if a known value is already No Travel, the checkpoint is No Travel, because a missing value can't make it safer.
- **Ranking:** I put No Travel miles first. The brief's order starts at Severe, but a blocked stretch is worse than a severe one.

## Simplifications

- **Even pace.** The model has no hours-of-service breaks, fuel stops or overnight rests, so a 35-hour route is treated as 35 hours of driving.
- **Weather resolution.** One forecast per grid cell of about 7 miles, at the nearest hour.
- **Truck weight.** An empty truck is assumed to weigh 35,000 lb.
- **Place search** covers only the US and Canada.
- **Very long trips.**
  - Open-Meteo's free tier allows 600 forecast locations a minute.
  - If a plan would need more than 550, the server checks the weather every 25 miles instead, then every 50, and shows a warning.
  - For scale: coast to coast at 10 miles needs about 1,000 locations.
- **No accounts and nothing stored.** Plans are cached for 10 minutes and place searches for 24 hours.
- **Rate limits per caller:** 60 plans an hour and 60 searches a minute.
- **Free tiers throughout.**
  - The caches live in the API's memory (one gunicorn worker), so they reset whenever Render restarts or sleeps.
  - Map tiles come from OpenFreeMap, which can take several seconds to load on a slow connection.

## Architecture

```
Browser ── React app (Vercel) ──► Django API (Render) ──► TomTom: truck routes, place search
   │                                      │
   │                                      └──► Cloudflare Worker ──► Open-Meteo: forecasts
   └──► OpenFreeMap: map tiles
```

- **The backend owns the rules.** Thresholds, risk levels and the recommendation are all decided in Django; the React app only displays the result.
- **Why the Cloudflare Worker:** Open-Meteo counts its free limits per IP address, and Render shares outbound IPs between customers. Open-Meteo counts requests from a Worker per Cloudflare account instead. The Worker checks a shared token and passes the query through unchanged.

| Path | Contents |
| --- | --- |
| `server/config/` | Django settings, root URLs, test settings |
| `server/trips/clients/` | HTTP clients for TomTom and Open-Meteo |
| `server/trips/services/` | Logic with no HTTP calls (geometry, risk, ranking, forecast shading), plus `planner.py`, which runs them in order and is the only module that calls the API clients |
| `server/trips/views.py`, `serializers.py` | Endpoints and input validation |
| `web/src/` | The React app: `components/`, `api/`, `hooks/`, `lib/` |
| `open-meteo-proxy/worker.js` | The Cloudflare Worker |
| `render.yaml` | Render Blueprint for the API |
| `PRODUCT.md`, `DESIGN.md` | Product brief and design system |

### API

| Method | Path | Returns |
| --- | --- | --- |
| `GET` | `/api/health/` | `{"status": "ok"}` |
| `GET` | `/api/places/?q=dallas` | Up to 5 places; queries need at least 3 characters |
| `POST` | `/api/trips/plan/` | The full plan |

```json
{
  "origin": { "lat": 32.7767, "lon": -96.797, "label": "Dallas, TX" },
  "destination": { "lat": 39.7392, "lon": -104.9903, "label": "Denver, CO" },
  "departure": "2026-12-06T06:00:00-06:00",
  "load_lb": 42000,
  "interval_miles": 25
}
```

A plan contains:
- **the routes:** geometry, checkpoints with ETA, weather and level, and a risk summary;
- **the recommendation:** the chosen route, the full ranking, the deciding rule and the reason;
- **the forecast shading:** 49 hourly levels per grid point;
- **any warnings;**
- **`interval_miles`:** the interval actually used.

Errors come back as `{"detail": "..."}` with a message safe to show:

| Status | Meaning |
| --- | --- |
| 400 | Invalid input |
| 422 | No truck route |
| 429 | Rate limit |
| 502, 503, 504 | A provider failed, hit its limit, or timed out |

## Run it locally

You need Python 3.13 with pipenv, Node 24, and a free TomTom API key from developer.tomtom.com.

```bash
# API on http://127.0.0.1:8000
cd server
cp .env.example .env            # then set TOMTOM_API_KEY
pipenv sync --dev
pipenv run python manage.py runserver
```

```bash
# App on http://localhost:5173
cd web
cp .env.example .env.development.local
npm ci
npm run dev
```

Locally the API calls Open-Meteo directly, so leave `OPEN_METEO_PROXY_URL` empty. In the dev server, http://localhost:5173/?sample=storm (or `?sample=calm`) loads a saved plan without calling the API. The storm sample has an invented storm and a forecast gap.

## Tests and CI

No test needs an API key. Every outbound TomTom and Open-Meteo call is faked.

| Folder | Command | What it covers |
| --- | --- | --- |
| `server/` | `pipenv run ruff check .` | Lint |
| `server/` | `pipenv run python -m pytest -q` | 166 tests (see below) |
| `web/` | `npm run lint` | ESLint |
| `web/` | `npm test` | 17 Vitest tests |
| `web/` | `npm run build` | Type check and production build |

The 166 backend tests cover:
- risk boundaries and load rules;
- ranking;
- geometry and forecast shading;
- both API clients;
- validation and rate limits;
- a full plan through Django, with only the provider calls faked.

GitHub Actions runs two workflows:
- **Backend tests:**
  1. Ruff;
  2. Django's deploy checks with debug off;
  3. pytest;
  4. starts gunicorn and calls `/api/health/`.
- **Frontend CI** (Node 24): `npm ci`, lint, tests, build.

**Not covered: browser end-to-end tests.** I left these out on purpose:
- The API flow is already tested end to end inside Django.
- The deploy is smoke-tested.
- A browser test would depend on WebGL and live map tiles, which were unreliable in headless runs.

With more time, I'd add one Playwright run against the saved sample plans.

## Deploy

1. **Cloudflare Worker.** Create a Worker, paste `open-meteo-proxy/worker.js`, and add a secret named `PROXY_TOKEN`.
2. **Render (the API).** Either use **New → Blueprint** with `render.yaml`, or create a Python web service with these settings:

   | Setting | Value |
   | --- | --- |
   | Root directory | `server` |
   | Build command | `pip install pipenv && pipenv requirements > requirements.txt && pip install -r requirements.txt` |
   | Start command | `gunicorn config.wsgi` |
   | Health check path | `/api/health/` |

   Set these environment variables:

   | Variable | Value |
   | --- | --- |
   | `DJANGO_DEBUG` | `0` |
   | `DJANGO_SECRET_KEY` | A long random value (the Blueprint generates one) |
   | `TOMTOM_API_KEY` | Your TomTom key |
   | `CORS_ALLOWED_ORIGINS` | The Vercel origin, without a trailing slash |
   | `OPEN_METEO_PROXY_URL` | The Worker's URL |
   | `OPEN_METEO_PROXY_TOKEN` | The same value as the Worker's `PROXY_TOKEN` |

   `THROTTLE_PLAN`, `THROTTLE_PLACES` and `DJANGO_HSTS_SECONDS` are optional.
3. **Vercel (the app).**
   - Root directory: `web`, with the Vite preset.
   - Set `VITE_API_URL` to the Render URL, without `/api` and without a trailing slash.
   - Redeploy after changing it: Vite builds the value into the app.

## Time spent

About 11 hours over December 3–6, within the 16-hour limit.
