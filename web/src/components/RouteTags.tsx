import type { ExpressionSpecification } from 'maplibre-gl'
import { useEffect, useState } from 'react'
import { Layer, useMap } from 'react-map-gl/maplibre'
import { figureFont, muted, routeBlue } from '../theme'

const SIZE = 20
const RATIO = 2

const imageName = (id: string, selected: boolean) => `route-tag-${id}-${selected ? 'on' : 'off'}`

/** The square route letter, drawn once per route and state. */
function tagImage(id: string, selected: boolean): ImageData {
  const size = SIZE * RATIO
  const line = 1.5 * RATIO
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const ctx = canvas.getContext('2d')!
  ctx.beginPath()
  ctx.roundRect(line / 2, line / 2, size - line, size - line, 2 * RATIO)
  ctx.fillStyle = '#ffffff'
  ctx.fill()
  ctx.lineWidth = line
  ctx.strokeStyle = selected ? routeBlue : muted
  ctx.stroke()
  ctx.font = `700 ${12 * RATIO}px ${figureFont}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillStyle = selected ? routeBlue : '#4b5d6e'
  ctx.fillText(id, size / 2, size / 2 + RATIO)
  return ctx.getImageData(0, 0, size, size)
}

/**
 * Route letters placed along each line as map symbols, like road shields, so they
 * give way to place labels instead of covering them.
 */
export function RouteTags(props: { source: string; routeIds: string[]; selectedRouteId: string | null; beforeId?: string }) {
  const { current: mapRef } = useMap()
  const [ready, setReady] = useState(false)
  const ids = props.routeIds.join(',')

  useEffect(() => {
    const map = mapRef?.getMap()
    if (!map) return
    let alive = true
    // Draw the letters only after the figure font is ready, or the canvas falls back to a system font.
    document.fonts
      .load(`700 12px ${figureFont}`)
      .catch(() => undefined)
      .then(() => {
        if (!alive) return
        for (const id of ids.split(',')) {
          for (const selected of [true, false]) {
            const name = imageName(id, selected)
            if (!map.hasImage(name)) map.addImage(name, tagImage(id, selected), { pixelRatio: RATIO })
          }
        }
        setReady(true)
      })
    return () => {
      alive = false
    }
  }, [mapRef, ids])

  if (!ready) return null
  const isSelected: ExpressionSpecification = ['==', ['get', 'id'], props.selectedRouteId ?? '']
  return (
    <Layer
      id="route-tags"
      source={props.source}
      beforeId={props.beforeId}
      type="symbol"
      layout={{
        'symbol-placement': 'line',
        'symbol-spacing': 360,
        'symbol-sort-key': ['case', isSelected, 0, 1],
        'icon-image': ['concat', 'route-tag-', ['get', 'id'], ['case', isSelected, '-on', '-off']],
        'icon-rotation-alignment': 'viewport',
        'icon-padding': 6,
      }}
    />
  )
}
