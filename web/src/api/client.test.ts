import { describe, expect, it } from 'vitest'
import { errorMessage } from './client'

describe('errorMessage', () => {
  it('reads a DRF detail message', () => {
    expect(errorMessage({ detail: 'No truck route found.' }, 422)).toBe('No truck route found.')
  })

  it('joins nested field errors', () => {
    expect(errorMessage({ destination: ['Destination must be at least a mile from the origin.'] }, 400)).toBe(
      'Destination must be at least a mile from the origin.',
    )
  })

  it('falls back by status', () => {
    expect(errorMessage(null, 429)).toMatch(/Too many requests/)
    expect(errorMessage(null, 502)).toMatch(/server had a problem/)
  })
})
