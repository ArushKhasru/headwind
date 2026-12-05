import Box from '@mui/material/Box'
import FormControlLabel from '@mui/material/FormControlLabel'
import Switch from '@mui/material/Switch'
import type { ExpressionSpecification } from 'maplibre-gl'
import { useEffect, useMemo, useRef, useState } from 'react'
import Map, { Layer, Marker, NavigationControl, Popup, Source, type MapLayerMouseEvent, type MapRef } from 'react-map-gl/maplibre'
import { LEVELS, type Plan } from '../api/types'
import { addHours, formatClock } from '../lib/format'
import { boundsOf, checkpointsGeoJSON, heatmapGeoJSON, heatmapSpacingMiles, positionAtHour, routesGeoJSON } from '../lib/geo'
import { LEVEL_LABEL } from '../lib/levels'
import { LEVEL_COLOR, UNRATED_COLOR, figureFont, ink, muted, paper, routeBlue, rule } from '../theme'
import { loadBasemap, type Basemap } from '../lib/basemap'
import '../lib/maplibre'
import { CheckpointDetails } from './CheckpointDetails'
import { LevelSwatch } from './RiskBadge'
import { RouteTags } from './RouteTags'

const INITIAL_VIEW = { longitude: -98.5, latitude: 39.5, zoom: 3.4 }
const METERS_PER_PIXEL_Z0 = 78271.517 // 512 px tiles at the equator

const levelColor = (property: ExpressionSpecification, fallback: string): ExpressionSpecification => [
  'match',
  property,
  0, LEVEL_COLOR.low,
  1, LEVEL_COLOR.moderate,
  2, LEVEL_COLOR.high,
  3, LEVEL_COLOR.severe,
  4, LEVEL_COLOR.no_travel,
  fallback,
]

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

export interface SelectedCheckpoint {
  routeId: string
  index: number
  source: 'map' | 'list'
}

export function MapView(props: {
  mobile: boolean
  plan: Plan | null
  hour: number
  selectedRouteId: string | null
  onSelectRoute: (id: string) => void
  checkpoint: SelectedCheckpoint | null
  onSelectCheckpoint: (checkpoint: SelectedCheckpoint | null) => void
}) {
  const { plan, hour, selectedRouteId } = props
  const mapRef = useRef<MapRef>(null)
  const [cursor, setCursor] = useState<string>('')
  const [showHeat, setShowHeat] = useState(true)
  const [basemap, setBasemap] = useState<Basemap | null>(null)

  useEffect(() => {
    let alive = true
    loadBasemap().then((loaded) => alive && setBasemap(loaded))
    return () => {
      alive = false
    }
  }, [])

  // Built once per plan; the hour only changes paint expressions below, never the data.
  const data = useMemo(() => {
    if (!plan) return null
    const meanLat = plan.heatmap.points.reduce((sum, p) => sum + p.lat, 0) / Math.max(1, plan.heatmap.points.length)
    const radiusMeters = heatmapSpacingMiles(plan.heatmap.points) * 1609.344 * 0.95
    const radiusAtZ0 = radiusMeters / (METERS_PER_PIXEL_Z0 * Math.cos((meanLat * Math.PI) / 180))
    return {
      routes: routesGeoJSON(plan.routes),
      checkpoints: checkpointsGeoJSON(plan.routes),
      heat: heatmapGeoJSON(plan.heatmap),
      heatRadius: ['interpolate', ['exponential', 2], ['zoom'], 0, radiusAtZ0, 20, radiusAtZ0 * 2 ** 20] as ExpressionSpecification,
      bounds: boundsOf(plan.routes),
    }
  }, [plan])

  // A new plan on a mounted map animates to fit. If the map mounts after the plan
  // (the basemap loads late), initialViewState below starts it already fitted.
  useEffect(() => {
    if (data) mapRef.current?.fitBounds(data.bounds, { padding: 64, duration: reducedMotion() ? 0 : 700 })
  }, [data])

  const hourKey: ExpressionSpecification = ['get', `h${hour}`]
  const isSelected: ExpressionSpecification = ['==', ['get', 'id'], selectedRouteId ?? '']
  const onSelectedRoute: ExpressionSpecification = ['==', ['get', 'route'], selectedRouteId ?? '']

  const click = (event: MapLayerMouseEvent) => {
    const feature = event.features?.[0]
    if (!feature) return
    if (feature.layer.id === 'checkpoints') {
      const { route, index } = feature.properties as { route: string; index: number }
      props.onSelectRoute(route)
      props.onSelectCheckpoint({ routeId: route, index, source: 'map' })
    } else if (feature.layer.id === 'route-hit') {
      props.onSelectRoute((feature.properties as { id: string }).id)
    }
  }

  const focused = plan && props.checkpoint
    ? plan.routes.find((r) => r.id === props.checkpoint?.routeId)?.checkpoints.find((c) => c.index === props.checkpoint?.index)
    : undefined
  const details = focused && props.checkpoint && plan && (
    <CheckpointDetails
      routeName={`Route ${props.checkpoint.routeId}`}
      checkpoint={focused}
      departure={plan.departure}
      onClose={() => props.onSelectCheckpoint(null)}
    />
  )
  const mobileDetails = props.mobile && props.checkpoint?.source === 'map' && details

  return (
    <Box sx={{ position: 'relative', height: '100%', minHeight: 320, bgcolor: paper }}>
      {basemap && (
      <Map
        ref={mapRef}
        initialViewState={data ? { bounds: data.bounds, fitBoundsOptions: { padding: 64 } } : INITIAL_VIEW}
        mapStyle={basemap.style}
        interactiveLayerIds={data ? ['checkpoints', 'route-hit'] : []}
        cursor={cursor}
        onMouseEnter={() => setCursor('pointer')}
        onMouseLeave={() => setCursor('')}
        onClick={click}
        dragRotate={false}
        touchPitch={false}
        attributionControl={{ compact: true }}
        style={{ position: 'absolute', inset: 0 }}
      >
        <NavigationControl position="top-right" showCompass={false} />
        {data && (
          <>
            <Source id="heat" type="geojson" data={data.heat}>
              <Layer
                id="heat"
                beforeId={basemap.firstSymbolId}
                type="circle"
                layout={{ visibility: showHeat ? 'visible' : 'none' }}
                paint={{
                  'circle-radius': data.heatRadius,
                  'circle-blur': 0.85,
                  'circle-color': levelColor(hourKey, UNRATED_COLOR),
                  'circle-opacity': ['match', hourKey, -1, 0.38, 1, 0.34, 2, 0.42, 3, 0.48, 4, 0.55, 0],
                  'circle-stroke-width': ['match', hourKey, -1, 1, 0],
                  'circle-stroke-color': UNRATED_COLOR,
                }}
              />
            </Source>
            <Source id="routes" type="geojson" data={data.routes}>
              <Layer
                id="route-casing"
                beforeId={basemap.firstSymbolId}
                type="line"
                layout={{ 'line-join': 'round', 'line-cap': 'round', 'line-sort-key': ['case', isSelected, 1, 0] }}
                paint={{ 'line-color': '#ffffff', 'line-width': ['case', isSelected, 9, 6] }}
              />
              <Layer
                id="route-line"
                beforeId={basemap.firstSymbolId}
                type="line"
                layout={{ 'line-join': 'round', 'line-cap': 'round', 'line-sort-key': ['case', isSelected, 1, 0] }}
                paint={{ 'line-color': ['case', isSelected, routeBlue, muted], 'line-width': ['case', isSelected, 5, 3] }}
              />
              <Layer id="route-hit" beforeId={basemap.firstSymbolId} type="line" paint={{ 'line-color': '#000', 'line-opacity': 0, 'line-width': 18 }} />
            </Source>
            <Source id="checkpoints" type="geojson" data={data.checkpoints}>
              <Layer
                id="checkpoints"
                beforeId={basemap.firstSymbolId}
                type="circle"
                layout={{ 'circle-sort-key': ['case', onSelectedRoute, 1, 0] }}
                paint={{
                  'circle-radius': ['case', onSelectedRoute, 6, 3.5],
                  'circle-color': ['case', onSelectedRoute, levelColor(['get', 'level'], UNRATED_COLOR), muted],
                  'circle-stroke-color': ['case', onSelectedRoute, '#ffffff', '#ffffff'],
                  'circle-stroke-width': ['case', onSelectedRoute, 2, 1],
                }}
              />
              <Layer
                id="checkpoint-focus"
                beforeId={basemap.firstSymbolId}
                type="circle"
                filter={['all', ['==', ['get', 'route'], props.checkpoint?.routeId ?? ''], ['==', ['get', 'index'], props.checkpoint?.index ?? -1]]}
                paint={{ 'circle-radius': 11, 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': ink, 'circle-stroke-width': 2 }}
              />
            </Source>
            {/* After the checkpoints, so the letters sit on top of the dots; clicks land on route-hit. */}
            <RouteTags
              source="routes"
              routeIds={plan?.routes.map((r) => r.id) ?? []}
              selectedRouteId={selectedRouteId}
              beforeId={basemap.firstSymbolId}
            />
            {plan?.routes.map((route) => {
              const position = positionAtHour(route, hour)
              const selected = route.id === selectedRouteId
              return (
                <Marker key={route.id} longitude={position.point[0]} latitude={position.point[1]} anchor="center" style={{ zIndex: selected ? 2 : 1 }}>
                  <Box
                    component="button"
                    type="button"
                    onClick={() => props.onSelectRoute(route.id)}
                    aria-label={`${route.name} truck at ${formatClock(addHours(plan.departure, hour))}: mile ${Math.round(position.mile)}${position.arrived ? ', arrived' : ''}`}
                    sx={{
                      width: 26,
                      height: 26,
                      p: 0,
                      display: 'grid',
                      placeItems: 'center',
                      borderRadius: '50%',
                      border: '2px solid #fff',
                      bgcolor: selected ? routeBlue : '#4b5d6e',
                      color: '#fff',
                      font: `700 13px ${figureFont}`,
                      cursor: 'pointer',
                      opacity: position.arrived && !selected ? 0.55 : 1,
                      boxShadow: '0 2px 6px rgb(29 43 58 / 0.35)',
                    }}
                  >
                    {route.id}
                  </Box>
                </Marker>
              )
            })}
            {!props.mobile && focused && details && (
              <Popup
                longitude={focused.lon}
                latitude={focused.lat}
                offset={14}
                maxWidth="300px"
                closeOnClick={false}
                closeButton={false}
                onClose={() => props.onSelectCheckpoint(null)}
              >
                {details}
              </Popup>
            )}
          </>
        )}
      </Map>
      )}

      {mobileDetails && (
        <Box component="section" aria-label="Checkpoint details" sx={{
          position: 'absolute', bottom: 28, left: 12, right: 12, zIndex: 3,
          maxHeight: 'calc(100% - 48px)', overflowY: 'auto', p: 1.5,
          bgcolor: 'background.paper', border: `1px solid ${rule}`, borderRadius: '3px',
        }}>
          {mobileDetails}
        </Box>
      )}
      <Box
        sx={{
          position: 'absolute',
          left: 12,
          bottom: 28,
          bgcolor: 'rgba(255,255,255,0.96)',
          border: `1px solid ${rule}`,
          borderRadius: '3px',
          px: 1.5,
          py: 1,
          display: mobileDetails ? 'none' : 'grid',
          gap: 0.5,
          fontSize: 13,
        }}
      >
        <Box sx={{ display: 'flex', flexWrap: 'wrap', columnGap: 1.5, rowGap: 0.5 }}>
          {LEVELS.map((level) => (
            <Box key={level} sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5, fontWeight: 500 }}>
              <LevelSwatch level={level} /> {LEVEL_LABEL[level]}
            </Box>
          ))}
          <Box sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.5, fontWeight: 500 }}>
            <LevelSwatch level={null} /> Unrated (forecast gap)
          </Box>
        </Box>
        <FormControlLabel
          control={<Switch size="small" checked={showHeat} onChange={(e) => setShowHeat(e.target.checked)} />}
          label={plan ? `Forecast shading for ${formatClock(addHours(plan.heatmap.start, hour))}` : 'Forecast shading'}
          disabled={!plan}
          sx={{ m: 0, '& .MuiFormControlLabel-label': { fontSize: 13 } }}
        />
      </Box>
    </Box>
  )
}
