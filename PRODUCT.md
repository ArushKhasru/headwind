# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React + Vite + TypeScript + MUI + MapLibre GL (`web/`), Django + Django REST Framework (`server/`). Frontend on Vercel, backend on Render. Routing and geocoding from TomTom (truck mode); weather from Open-Meteo, reached in production through a Cloudflare Worker (`open-meteo-proxy/`) because Open-Meteo's free limits are per IP and Render's outbound IPs are shared.

## Users

Primary: a dispatcher at a desk, on a laptop, planning a trip for a truck driver before departure. They compare three route options and pick the safest one that is still reasonably fast. Secondary: the driver checking the plan on a phone before leaving.

The app is also a take-home assessment. Spotter AI engineers judge it through the hosted app and a 5–10 minute Loom walkthrough.

## Product Purpose

Headwind helps choose the safest truck route by weather, load weight and travel time. The user enters origin, destination, departure date/time, load weight and a checkpoint interval (10 / 25 / 50 mi). The app returns 3 routes, samples the forecast at each checkpoint for the truck's estimated arrival time there, classifies risk with fixed rules, recommends one route, and shows a 0–48 hour weather heatmap along the trip corridor.

Success means the dispatcher can see which route to take and why within a few seconds, and can check any checkpoint's ETA and weather.

## Positioning

Weather is checked where the truck will be, at the time it will be there, not at departure. Risk also depends on load: heavy loads hit "Severe" and "No Travel" at lower wind speeds.

## Operating Context

Desk use before a trip; repeated planning across a shift. Map is the main canvas; the route comparison is the decision surface.

## Capabilities and Constraints

- Risk levels: Low, Moderate, High, Severe, No Travel. Thresholds for wind (mph), rain (in/hr) and snow (in/hr) plus load rules are fixed by the assessment brief.
- Recommendation order: fewest No Travel miles, fewest Severe miles, fewest High miles, lowest average risk, shortest travel time.
- Forecast data covers roughly the next 7 days; the heatmap slider covers 0–48 h from departure.
- Free API tiers only. Backend free tier sleeps and cold-starts.
- Open-Meteo's free tier allows 600 forecast locations a minute. When a plan would need more than 550, the backend checks every 25 mi (then 50 mi) instead of the requested interval and says so in a warning; the trip summary shows the interval actually used.
- A missing forecast leaves a checkpoint Unrated; a route with an unrated checkpoint is shown but not ranked. A known No Travel value still makes the checkpoint No Travel.
- After planning, the form collapses to a trip summary with "Edit trip", so the dispatcher can change one input and re-plan.
- Assessment limit: 16 work hours over 4 days. Correctness and clarity over extra features.

## Brand Commitments

Product name: Headwind. Not Spotter-branded.

## Evidence on Hand

No users, testimonials or metrics. Do not invent any.

## Product Principles

1. The recommendation must always explain itself (which rule decided it).
2. Risk is shown the same way everywhere: same five levels, same colors, same words.
3. Show the data behind a level (wind, rain, snow, ETA) one click away.
4. Smooth interaction over extra features: the forecast slider never waits on the network.

## Accessibility & Inclusion

Risk must never be told by color alone: always pair it with a label or text. Keyboard-usable form and slider.
