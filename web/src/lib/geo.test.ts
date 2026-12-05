import { describe, expect, it } from 'vitest'
import type { Route } from '../api/types'
import { checkpointAtMile, haversineMiles, heatmapGeoJSON, pointAtFraction, positionAtHour } from './geo'

const route = {
  id: 'A',
  length_miles: 100,
  duration_seconds: 2 * 3600,
  geometry: [
    [-100, 35],
    [-100, 36],
    [-100, 36.5],
  ],
  checkpoints: [0, 25, 50, 75, 100].map((mile, index) => ({ index, mile })),
} as unknown as Route

describe('pointAtFraction', () => {
  it('walks the polyline by distance, not by vertex count', () => {
    const [lon, lat] = pointAtFraction(route.geometry, 0.5)
    expect(lon).toBe(-100)
    expect(lat).toBeCloseTo(35.75, 3)
  })

  it('clamps to the ends', () => {
    expect(pointAtFraction(route.geometry, -1)).toEqual([-100, 35])
    expect(pointAtFraction(route.geometry, 2)).toEqual([-100, 36.5])
  })
})

describe('positionAtHour', () => {
  it('moves at an even pace and stops at the destination', () => {
    expect(positionAtHour(route, 1).mile).toBeCloseTo(50)
    expect(positionAtHour(route, 1).arrived).toBe(false)
    expect(positionAtHour(route, 5).mile).toBeCloseTo(100)
    expect(positionAtHour(route, 5).arrived).toBe(true)
  })
})

describe('checkpointAtMile', () => {
  it('picks the nearest checkpoint', () => {
    expect(checkpointAtMile(route.checkpoints, 37).index).toBe(1)
    expect(checkpointAtMile(route.checkpoints, 38).index).toBe(2)
  })
})

describe('heatmapGeoJSON', () => {
  it('stores every hour as its own property and missing hours as -1', () => {
    const collection = heatmapGeoJSON({
      start: '2026-12-06T12:00:00Z',
      hours: 3,
      points: [{ lat: 35, lon: -100, risk: [0, null, 4] }],
    })
    expect(collection.features[0].properties).toEqual({ h0: 0, h1: -1, h2: 4 })
    expect(collection.features[0].geometry.coordinates).toEqual([-100, 35])
  })
})

it('haversine matches a known distance', () => {
  // One degree of latitude is about 69 miles.
  expect(haversineMiles([-100, 35], [-100, 36])).toBeCloseTo(69.1, 0)
})
