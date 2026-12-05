// Shapes of the Django API responses (server/trips/services/planner.py).

export const LEVELS = ['low', 'moderate', 'high', 'severe', 'no_travel'] as const
export type Level = (typeof LEVELS)[number]

/** Heatmap cells carry the level as its index in LEVELS (0 = low … 4 = no_travel). */
export type LevelIndex = 0 | 1 | 2 | 3 | 4

export interface Place {
  label: string
  lat: number
  lon: number
  kind?: string
}

export interface PlanRequest {
  origin: Place
  destination: Place
  /** ISO 8601 with an offset. */
  departure: string
  load_lb: number
  interval_miles: 10 | 25 | 50
}

export interface Weather {
  forecast_time: string
  wind_mph: number | null
  gust_mph: number | null
  rain_in_per_hr: number | null
  snow_in_per_hr: number | null
}

export type Driver = 'wind' | 'rain' | 'snow'

export interface Checkpoint {
  index: number
  mile: number
  lat: number
  lon: number
  eta: string
  /** null when a forecast value is missing and nothing known is already No Travel. */
  level: Level | null
  drivers: Driver[]
  load_raised_wind: boolean
  weather: Weather | null
}

export interface RouteRisk {
  miles_by_level: Record<Level, number>
  average_risk: number
  worst_level: Level
}

export interface Route {
  id: string
  name: string
  source: 'tomtom' | 'detour'
  length_miles: number
  duration_seconds: number
  duration_text: string
  traffic_delay_seconds: number
  arrival: string
  /** GeoJSON order: [lon, lat]. */
  geometry: [number, number][]
  /** null when any checkpoint is unrated; the route is then left out of the ranking. */
  risk: RouteRisk | null
  checkpoints: Checkpoint[]
}

export type Criterion = 'no_travel_miles' | 'severe_miles' | 'high_miles' | 'average_risk' | 'duration'

export interface Recommendation {
  route_id: string | null
  ranked_route_ids: string[]
  decided_by: Criterion | null
  reason: string
  no_travel_on_every_route: boolean
}

export interface HeatmapPoint {
  lat: number
  lon: number
  /** One value per hour from departure; null where the forecast is missing. */
  risk: (LevelIndex | null)[]
}

export interface Plan {
  departure: string
  load_lb: number
  interval_miles: number
  levels: Level[]
  recommendation: Recommendation
  routes: Route[]
  heatmap: { start: string; hours: number; points: HeatmapPoint[] }
  warnings: string[]
}
