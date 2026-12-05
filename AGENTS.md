# Working on Headwind

Headwind is a React and Django truck-routing assessment. A dispatcher compares routes using the weather forecast at the truck's estimated arrival time at each checkpoint. Keep changes small enough for Arush to explain in an interview. The assessment budget is 16 work hours over four days.

## Working with Arush

- For a review or a request for suggestions, inspect the code and report findings. Edit files when Arush asks for an implementation or approves a specific change.
- Commit and push only when Arush authorizes those actions for the current work. On a stacked PR, check the active branch, its base, and the working tree first. Stage the files that belong to that PR and preserve unrelated local work.
- Arush handles account creation, sign-in, API keys, the Loom recording, and final submission unless he explicitly authorizes an action in chat. Keep credentials out of Git, logs, and frontend code.
- Use plain, direct answers. Lead reviews with the most important finding, its impact, and the file location. Use the “i have adhd” skill when available. Summarize which checks ran and what still needs verification.

## Where changes belong

- `server/config/` contains Django settings and root URLs. `server/trips/` owns the API. Its `clients/` modules talk to TomTom and Open-Meteo. Its `services/` modules sample checkpoints, calculate risk, and rank routes.
- `open-meteo-proxy/worker.js` is a Cloudflare Worker that forwards forecast requests to Open-Meteo. Production uses it because Open-Meteo counts free limits per IP and Render's outbound IPs are shared.
- `web/` contains the React, TypeScript, Vite, and Material UI app. Run npm commands there. Keep `web/package.json` and `web/package-lock.json` together in Git.
- The backend owns risk thresholds and recommendations. The frontend displays the API result. A missing forecast can leave a checkpoint unrated, while a known No Travel condition still blocks that stretch. Preserve that distinction on the map and in route summaries.
- Keep test runs independent of provider credentials. For an endpoint integration test, exercise Django and the planner together and fake the outbound provider HTTP calls.

## Local checks

| Working directory | Purpose | Command |
| --- | --- | --- |
| `server/` | Install locked dependencies, including test tools (Python 3.13) | `pipenv sync --dev` |
| `server/` | Lint Python | `pipenv run ruff check .` |
| `server/` | Check Django settings and URLs with isolated test settings | `pipenv run python manage.py check --settings=config.test_settings` |
| `server/` | Run the backend tests | `pipenv run python -m pytest -q` |
| `web/` | Install locked frontend dependencies (Node 24) | `npm ci` |
| `web/` | Lint the frontend | `npm run lint` |
| `web/` | Run the frontend tests | `npm test` |
| `web/` | Type-check and build for production | `npm run build` |

For a CI failure, check the steps in the matching workflow:

- `.github/workflows/backend-tests.yml` runs the `server/` checks. Its Django system check uses the normal settings with debug disabled.
- `.github/workflows/frontend-ci.yml` runs the `web/` checks on Node 24: `npm ci`, lint, tests, then build.
