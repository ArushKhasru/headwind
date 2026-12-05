import { describe, expect, it } from 'vitest'
import { formatClock, formatDuration, hoursBetween, localInputToIso, parseLoadLb } from './format'

describe('format', () => {
  it('accepts whole pounds and properly grouped thousands', () => {
    expect(['0', '4000', ' 4,000 ', '80,000'].map(parseLoadLb)).toEqual([0, 4000, 4000, 80000])
  })

  it('rejects invalid weights without reinterpreting their digits', () => {
    for (const input of ['', '4,000.5', '-4000', '4,00', '1e3', '80,001']) expect(parseLoadLb(input)).toBeNull()
  })
  it('formats durations like the server does', () => {
    expect(formatDuration(13 * 3600 + 5 * 60)).toBe('13 h 05')
  })

  it('formats a clock time in a given zone', () => {
    expect(formatClock('2026-12-06T21:00:00Z', 'America/Chicago')).toBe('Sun 15:00')
  })

  it('counts hours between ISO times', () => {
    expect(hoursBetween('2026-12-06T12:00:00Z', '2026-12-06T21:30:00Z')).toBe(9.5)
  })

  it('adds the local UTC offset to a datetime-local value', () => {
    const iso = localInputToIso('2026-12-06T06:00')
    expect(iso).toMatch(/^2026-12-06T06:00:00[+-]\d{2}:\d{2}$/)
    expect(new Date(iso).getHours()).toBe(6)
  })
})
