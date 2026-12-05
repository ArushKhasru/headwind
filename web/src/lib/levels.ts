import { LEVELS, type Level } from '../api/types'

export const LEVEL_LABEL: Record<Level, string> = {
  low: 'Low',
  moderate: 'Moderate',
  high: 'High',
  severe: 'Severe',
  no_travel: 'No Travel',
}

export const UNRATED_LABEL = 'Unrated'

export function levelLabel(level: Level | null): string {
  return level === null ? UNRATED_LABEL : LEVEL_LABEL[level]
}

export function levelIndex(level: Level): number {
  return LEVELS.indexOf(level)
}
