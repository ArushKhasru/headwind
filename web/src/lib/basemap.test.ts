import type { StyleSpecification } from 'maplibre-gl'
import { expect, it } from 'vitest'
import { coolPaper } from './basemap'

it('recolours the ground, land and water and leaves labels alone', () => {
  const style = {
    version: 8,
    sources: {},
    layers: [
      { id: 'background', type: 'background', paint: { 'background-color': 'rgb(242,243,240)' } },
      { id: 'water', type: 'fill', source: 'openmaptiles', 'source-layer': 'water', paint: { 'fill-color': 'grey' } },
      { id: 'park', type: 'fill', source: 'openmaptiles', 'source-layer': 'park', paint: { 'fill-color': 'green', 'fill-opacity': 0.5 } },
      { id: 'label_city', type: 'symbol', source: 'openmaptiles', 'source-layer': 'place', paint: { 'text-color': '#000' } },
    ],
  } as unknown as StyleSpecification

  const [background, water, park, label] = coolPaper(style).layers as unknown as { paint: Record<string, unknown> }[]
  expect(background.paint['background-color']).toBe('#eef2f5')
  expect(water.paint['fill-color']).toBe('#cfdbe5')
  expect(park.paint).toEqual({ 'fill-color': '#e3e9ee', 'fill-opacity': 0.5 })
  expect(label.paint['text-color']).toBe('#000')
})
