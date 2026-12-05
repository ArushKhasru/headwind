import type { Feature, FeatureCollection, LineString, Point } from 'geojson'
import type { Checkpoint, Plan, Route } from '../api/types'
import { levelIndex } from './levels'

type LonLat = [number, number]

const EARTH_RADIUS_MILES = 3958.7613
const toRad = (deg: number) => (deg * Math.PI) / 180

export function haversineMiles([lon1, lat1]: LonLat, [lon2, lat2]: LonLat): number {
  const h = Math.sin(toRad(lat2 - lat1) / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(toRad(lon2 - lon1) / 2) ** 2
  return 2 * EARTH_RADIUS_MILES * Math.asin(Math.sqrt(h))
}

/** The point `fraction` of the way along a polyline, by distance. */
export function pointAtFraction(line: LonLat[], fraction: number): LonLat {
  if (line.length === 1 || fraction <= 0) return line[0]
  const lengths = [0]
  for (let i = 1; i < line.length; i++) lengths.push(lengths[i - 1] + haversineMiles(line[i - 1], line[i]))
  const target = Math.min(fraction, 1) * lengths[lengths.length - 1]
  let i = 1
  while (i < lengths.length - 1 && lengths[i] < target) i++
  const segment = lengths[i] - lengths[i - 1]
  const t = segment === 0 ? 0 : (target - lengths[i - 1]) / segment
  const [lonA, latA] = line[i - 1]
  const [lonB, latB] = line[i]
  return [lonA + t * (lonB - lonA), latA + t * (latB - latA)]
}

export function boundsOf(routes: Route[]): [LonLat, LonLat] {
  let minLon = Infinity, minLat = Infinity, maxLon = -Infinity, maxLat = -Infinity
  for (const route of routes) {
    for (const [lon, lat] of route.geometry) {
      minLon = Math.min(minLon, lon); maxLon = Math.max(maxLon, lon)
      minLat = Math.min(minLat, lat); maxLat = Math.max(maxLat, lat)
    }
  }
  return [[minLon, minLat], [maxLon, maxLat]]
}

export function routesGeoJSON(routes: Route[]): FeatureCollection<LineString, { id: string }> {
  return {
    type: 'FeatureCollection',
    features: routes.map((route) => ({
      type: 'Feature',
      properties: { id: route.id },
      geometry: { type: 'LineString', coordinates: route.geometry },
    })),
  }
}

export interface CheckpointProps {
  route: string
  index: number
  /** Level index 0–4, or -1 when unrated. */
  level: number
}

export function checkpointsGeoJSON(routes: Route[]): FeatureCollection<Point, CheckpointProps> {
  const features: Feature<Point, CheckpointProps>[] = []
  for (const route of routes) {
    for (const checkpoint of route.checkpoints) {
      features.push({
        type: 'Feature',
        id: features.length,
        properties: { route: route.id, index: checkpoint.index, level: checkpoint.level === null ? -1 : levelIndex(checkpoint.level) },
        geometry: { type: 'Point', coordinates: [checkpoint.lon, checkpoint.lat] },
      })
    }
  }
  return { type: 'FeatureCollection', features }
}

/**
 * Heatmap points with one property per forecast hour (h0 … h48), so the map can
 * switch hours by changing a paint expression instead of uploading new data.
 * Missing forecasts become -1.
 */
export function heatmapGeoJSON(heatmap: Plan['heatmap']): FeatureCollection<Point, Record<string, number>> {
  return {
    type: 'FeatureCollection',
    features: heatmap.points.map((point) => {
      const properties: Record<string, number> = {}
      point.risk.forEach((level, hour) => {
        properties[`h${hour}`] = level ?? -1
      })
      return { type: 'Feature', properties, geometry: { type: 'Point', coordinates: [point.lon, point.lat] } }
    }),
  }
}

/** Typical distance between neighbouring heatmap points, so each dot can cover its cell. */
export function heatmapSpacingMiles(points: Plan['heatmap']['points']): number {
  if (points.length < 2) return 10
  const sample = points.slice(0, 60)
  const nearest = sample.map((a) => {
    let best = Infinity
    for (const b of points) {
      if (a === b) continue
      best = Math.min(best, haversineMiles([a.lon, a.lat], [b.lon, b.lat]))
    }
    return best
  })
  nearest.sort((x, y) => x - y)
  return nearest[Math.floor(nearest.length / 2)]
}

/** Where a truck on `route` is `hour` hours after departure, at the route's even pace. */
export function positionAtHour(route: Route, hour: number): { fraction: number; mile: number; point: LonLat; arrived: boolean } {
  const fraction = Math.max(0, Math.min(1, (hour * 3600) / route.duration_seconds))
  return {
    fraction,
    mile: fraction * route.length_miles,
    point: pointAtFraction(route.geometry, fraction),
    arrived: fraction >= 1,
  }
}

/** The checkpoint whose stretch of road contains `mile` (each covers half the gap either side). */
export function checkpointAtMile(checkpoints: Checkpoint[], mile: number): Checkpoint {
  let best = checkpoints[0]
  for (const checkpoint of checkpoints) {
    if (Math.abs(checkpoint.mile - mile) < Math.abs(best.mile - mile)) best = checkpoint
  }
  return best
}
