import type { LevelIndex, Plan, Route } from '../api/types'
import { haversineMiles } from './geo'

export interface FieldRun {
  fromHour: number
  toHour: number
  level: LevelIndex | null
}

export interface FieldRow {
  fromMile: number
  toMile: number
  runs: FieldRun[]
}

/**
 * The forecast risk along one route for every hour of the heatmap: each checkpoint's
 * stretch of road (half the gap to its neighbours) takes the hourly risk of the nearest
 * heatmap cell. Consecutive hours at the same level are merged into one run.
 * A stretch outside the sampled corridor is unrated for the whole forecast.
 */
export function routeRiskField(route: Route, heatmap: Plan['heatmap'], maxDistanceMiles: number): FieldRow[] {
  const { checkpoints } = route
  const rows: FieldRow[] = []
  checkpoints.forEach((checkpoint, i) => {
    let nearest: Plan['heatmap']['points'][number] | null = null
    let best = Infinity
    for (const point of heatmap.points) {
      const d = haversineMiles([checkpoint.lon, checkpoint.lat], [point.lon, point.lat])
      if (d < best) {
        best = d
        nearest = point
      }
    }
    const fromMile = i === 0 ? 0 : (checkpoints[i - 1].mile + checkpoint.mile) / 2
    const toMile = i === checkpoints.length - 1 ? checkpoint.mile : (checkpoint.mile + checkpoints[i + 1].mile) / 2
    if (!nearest || best > maxDistanceMiles) {
      rows.push({ fromMile, toMile, runs: [{ fromHour: 0, toHour: heatmap.hours, level: null }] })
      return
    }
    const runs: FieldRun[] = []
    nearest.risk.forEach((level, hour) => {
      const last = runs[runs.length - 1]
      if (last && last.level === level) last.toHour = hour + 1
      else runs.push({ fromHour: hour, toHour: hour + 1, level })
    })
    rows.push({ fromMile, toMile, runs })
  })
  return rows
}
