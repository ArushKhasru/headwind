import type { LayerSpecification, StyleSpecification } from 'maplibre-gl'
import { paper } from '../theme'

const POSITRON_URL = 'https://tiles.openfreemap.org/styles/positron'

const LAND = '#e3e9ee'
const WATER = '#cfdbe5'

export interface Basemap {
  style: StyleSpecification | string
  /** Our layers go just below this one, so place and road labels stay on top. */
  firstSymbolId?: string
}

/** OpenFreeMap Positron, recoloured from its warm grey to the app's cool paper ground. */
export function coolPaper(style: StyleSpecification): StyleSpecification {
  const layers = style.layers.map((layer): LayerSpecification => {
    if (layer.type === 'background') return { ...layer, paint: { ...layer.paint, 'background-color': paper } }
    if (layer.type === 'fill') {
      const source = layer['source-layer']
      if (source === 'water') return { ...layer, paint: { ...layer.paint, 'fill-color': WATER } }
      if (source === 'park' || source === 'landcover' || source === 'landuse' || source === 'building') {
        return { ...layer, paint: { ...layer.paint, 'fill-color': LAND } }
      }
      if (layer.id === 'road_area_pier') return { ...layer, paint: { ...layer.paint, 'fill-color': paper } }
    }
    if (layer.type === 'line' && layer.id === 'road_pier') return { ...layer, paint: { ...layer.paint, 'line-color': paper } }
    return layer
  })
  return { ...style, layers }
}

let pending: Promise<Basemap> | null = null

/** Fetched once per page; falls back to the stock style URL if the fetch fails. */
export function loadBasemap(): Promise<Basemap> {
  pending ??= fetch(POSITRON_URL)
    .then((response) => {
      if (!response.ok) throw new Error(String(response.status))
      return response.json() as Promise<StyleSpecification>
    })
    .then((style) => ({ style: coolPaper(style), firstSymbolId: style.layers.find((l) => l.type === 'symbol')?.id }))
    .catch(() => ({ style: POSITRON_URL }))
  return pending
}
