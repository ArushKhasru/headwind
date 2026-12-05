import { setWorkerUrl } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'

// MapLibre finds its worker relative to its own file, which Vite moves when it bundles
// dependencies. Point it at the worker explicitly so dev and production builds both load it.
setWorkerUrl(workerUrl)
