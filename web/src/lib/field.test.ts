import { expect, it } from 'vitest'
import type { Route } from '../api/types'
import { routeRiskField } from './field'

const route = {
  checkpoints: [
    { mile: 0, lat: 35, lon: -100 },
    { mile: 25, lat: 35.36, lon: -100 },
    { mile: 50, lat: 35.72, lon: -100 },
  ],
} as unknown as Route

const heatmap = {
  start: '2026-12-06T12:00:00Z',
  hours: 4,
  points: [
    { lat: 35, lon: -100, risk: [0, 0, 3, 3] as const },
    { lat: 35.4, lon: -100, risk: [1, null, null, 4] as const },
  ],
}

it('gives each checkpoint stretch the hourly risk of its nearest cell, merged into runs', () => {
  const rows = routeRiskField(route, { ...heatmap, points: heatmap.points.map((p) => ({ ...p, risk: [...p.risk] })) }, 10)

  // The third checkpoint is ~22 miles from the nearest cell, outside this forecast's reach.
  expect(rows).toHaveLength(3)
  expect(rows[2]).toEqual({ fromMile: 37.5, toMile: 50, runs: [{ fromHour: 0, toHour: 4, level: null }] })
  expect(rows[0]).toEqual({
    fromMile: 0,
    toMile: 12.5,
    runs: [
      { fromHour: 0, toHour: 2, level: 0 },
      { fromHour: 2, toHour: 4, level: 3 },
    ],
  })
  expect(rows[1].fromMile).toBe(12.5)
  expect(rows[1].toMile).toBe(37.5)
  expect(rows[1].runs).toEqual([
    { fromHour: 0, toHour: 1, level: 1 },
    { fromHour: 1, toHour: 3, level: null },
    { fromHour: 3, toHour: 4, level: 4 },
  ])
})
