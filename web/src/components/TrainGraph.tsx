import Box from '@mui/material/Box'
import IconButton from '@mui/material/IconButton'
import Slider from '@mui/material/Slider'
import Typography from '@mui/material/Typography'
import { memo, useEffect, useLayoutEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { LEVELS, type Plan, type Route } from '../api/types'
import { addHours, formatClock, hoursBetween } from '../lib/format'
import { routeRiskField } from '../lib/field'
import { checkpointAtMile, heatmapSpacingMiles, positionAtHour } from '../lib/geo'
import { LEVEL_COLOR, UNRATED_COLOR, figureFont, ink, muted, paper, routeBlue, rule } from '../theme'
import { PauseIcon, PlayIcon } from './icons'
import { RouteChip } from './RouteTable'
import { RiskBadge } from './RiskBadge'

const M = { left: 56, right: 20, top: 30, bottom: 26 }
const PLAY_STEP_MS = 450

function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [width, setWidth] = useState(0)
  useLayoutEffect(() => {
    if (!ref.current) return
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [])
  return [ref, width] as const
}

function niceMax(miles: number): number {
  const step = miles > 600 ? 200 : 100
  return Math.max(step, Math.ceil(miles / step) * step)
}

interface Scales {
  x: (hours: number) => number
  y: (miles: number) => number
  plotW: number
  plotH: number
  maxMiles: number
  hours: number
}

/** Forecast risk along the selected route at every hour and mile: where the truck would meet weather if it were there then. */
const RiskField = memo(function RiskField({ plan, route, s }: { plan: Plan; route: Route; s: Scales }) {
  const rows = useMemo(() => routeRiskField(route, plan.heatmap, heatmapSpacingMiles(plan.heatmap.points) * 1.5), [plan, route])
  return (
    <g clipPath="url(#plot)" shapeRendering="crispEdges">
      {rows.flatMap((row, r) =>
        row.runs
          .filter((run) => run.level !== 0)
          .map((run, i) => (
            <rect
              key={`${r}-${i}`}
              x={s.x(run.fromHour)}
              width={s.x(run.toHour) - s.x(run.fromHour)}
              y={s.y(row.toMile)}
              height={Math.max(1, s.y(row.fromMile) - s.y(row.toMile))}
              fill={run.level === null ? 'url(#forecast-gap)' : LEVEL_COLOR[LEVELS[run.level]]}
              opacity={run.level === null ? 1 : 0.26}
            />
          )),
      )}
    </g>
  )
})

const RouteLines = memo(function RouteLines({ plan, selectedId, s }: { plan: Plan; selectedId: string | null; s: Scales }) {
  const toPath = (points: [number, number][]) => points.map(([h, mile], i) => `${i ? 'L' : 'M'}${s.x(h).toFixed(1)},${s.y(mile).toFixed(1)}`).join('')
  const others = plan.routes.filter((r) => r.id !== selectedId)
  const selected = plan.routes.find((r) => r.id === selectedId)
  return (
    <g clipPath="url(#plot)">
      {plan.routes.map((route) => {
        const arrivedAt = route.duration_seconds / 3600
        return (
          <path
            key={`wait-${route.id}`}
            d={toPath([[arrivedAt, route.length_miles], [s.hours, route.length_miles]])}
            fill="none"
            stroke={route.id === selectedId ? routeBlue : muted}
            strokeWidth={1.5}
            strokeDasharray="2 4"
          />
        )
      })}
      {others.map((route) => (
        <path
          key={route.id}
          d={toPath(route.checkpoints.map((c) => [hoursBetween(plan.departure, c.eta), c.mile]))}
          fill="none"
          stroke={muted}
          strokeWidth={1.75}
        />
      ))}
      {selected && (
        <path
          d={toPath(selected.checkpoints.map((c) => [hoursBetween(plan.departure, c.eta), c.mile]))}
          fill="none"
          stroke={routeBlue}
          strokeWidth={3}
          strokeLinejoin="round"
        />
      )}
    </g>
  )
})

const Grid = memo(function Grid({ plan, s }: { plan: Plan | null; s: Scales }) {
  const hourLines = Array.from({ length: s.hours + 1 }, (_, h) => h)
  const mileStep = s.maxMiles > 600 ? 200 : 100
  const mileLines = Array.from({ length: s.maxMiles / mileStep + 1 }, (_, i) => i * mileStep)
  return (
    <g fontFamily={figureFont} fontWeight={500} fontSize={12} fill="#4c5d6d">
      {hourLines.map((h) => (
        <line key={h} x1={s.x(h)} x2={s.x(h)} y1={0} y2={s.plotH} stroke={h % 6 === 0 ? rule : paper} strokeWidth={1} shapeRendering="crispEdges" />
      ))}
      {mileLines.map((mile) => (
        <g key={mile}>
          <line x1={0} x2={s.plotW} y1={s.y(mile)} y2={s.y(mile)} stroke={mile === 0 ? ink : '#e3e8ed'} strokeWidth={1} shapeRendering="crispEdges" />
          <text x={-8} y={s.y(mile) + 4} textAnchor="end">{mile === 0 ? '0 mi' : mile}</text>
        </g>
      ))}
      {hourLines.filter((h) => h % (s.plotW < 520 ? 24 : 12) === 0).map((h) => (
        <text key={h} x={s.x(h)} y={s.plotH + 18} textAnchor={h === 0 ? 'start' : h === s.hours ? 'end' : 'middle'}>
          {plan ? formatClock(addHours(plan.departure, h)) : `+${h} h`}
        </text>
      ))}
    </g>
  )
})

function Readout({ plan, hour, selectedId, onSelectRoute }: { plan: Plan; hour: number; selectedId: string | null; onSelectRoute: (id: string) => void }) {
  const time = addHours(plan.departure, hour)
  const zone = new Intl.DateTimeFormat('en-US', { timeZoneName: 'short' }).formatToParts(time).find((p) => p.type === 'timeZoneName')?.value
  return (
    <Box sx={{ display: 'grid', alignContent: 'start', gap: 1,
      '@container (min-width: 440px) and (max-width: 759px)': { gridTemplateColumns: 'repeat(3, minmax(0, 1fr))' },
    }}>
      <Typography component="h3" sx={{ gridColumn: '1 / -1', fontSize: 16, fontWeight: 600, lineHeight: 1.2 }}>
        {formatClock(time)} <Box component="span" sx={{ fontWeight: 400, color: 'text.secondary', fontSize: 13 }}>{zone} · +{hour} h</Box>
      </Typography>
      {plan.routes.map((route) => {
        const at = positionAtHour(route, hour)
        const checkpoint = checkpointAtMile(route.checkpoints, at.mile)
        const wind = checkpoint.weather?.wind_mph
        const snow = checkpoint.weather?.snow_in_per_hr
        return (
          <Box
            key={route.id}
            component="button"
            type="button"
            onClick={() => onSelectRoute(route.id)}
            aria-pressed={route.id === selectedId}
            sx={{
              all: 'unset',
              cursor: 'pointer',
              display: 'grid',
              gridTemplateColumns: 'auto 1fr',
              columnGap: 1,
              alignItems: 'start',
              py: 0.75,
              borderTop: `1px solid ${rule}`,
              '&:focus-visible': { outline: `2px solid ${routeBlue}`, outlineOffset: 2 },
            }}
          >
            <RouteChip route={route} selected={route.id === selectedId} />
            <Box sx={{ display: 'grid', gap: 0.25, fontSize: 14 }}>
              {at.arrived ? (
                <span>Arrived {formatClock(route.arrival)}</span>
              ) : (
                <>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', gap: 1 }}>
                    <span>
                      Mile <b>{Math.round(at.mile)}</b> of {Math.round(route.length_miles)}
                    </span>
                    <RiskBadge level={checkpoint.level} size="small" />
                  </Box>
                  <Box component="span" sx={{ color: 'text.secondary', fontFamily: figureFont, fontWeight: 500, fontSize: 13 }}>
                    Wind {wind == null ? '—' : `${Math.round(wind)} mph`} · Snow {snow == null ? '—' : `${snow.toFixed(2)} in/h`}
                  </Box>
                </>
              )}
            </Box>
          </Box>
        )
      })}
    </Box>
  )
}

export function TrainGraph(props: {
  plan: Plan | null
  hour: number
  onHour: (hour: number) => void
  selectedRouteId: string | null
  onSelectRoute: (id: string) => void
}) {
  const { plan, hour, onHour } = props
  const hours = plan ? plan.heatmap.hours - 1 : 48
  const [ref, width] = useWidth<HTMLDivElement>()
  const height = 190
  const [playing, setPlaying] = useState(false)

  const s = useMemo<Scales>(() => {
    const plotW = Math.max(100, width - M.left - M.right)
    const plotH = height - M.top - M.bottom
    const maxMiles = niceMax(plan ? Math.max(...plan.routes.map((r) => r.length_miles)) : 600)
    return { x: (h) => (h / hours) * plotW, y: (mile) => plotH - (mile / maxMiles) * plotH, plotW, plotH, maxMiles, hours }
  }, [width, plan, hours])

  useEffect(() => {
    if (!playing) return
    const timer = window.setInterval(() => {
      onHour(Math.min(hours, hour + 1))
      if (hour + 1 >= hours) setPlaying(false)
    }, PLAY_STEP_MS)
    return () => window.clearInterval(timer)
  }, [playing, hour, hours, onHour])

  const scrubTo = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect()
    const h = Math.round(((event.clientX - box.left - M.left) / s.plotW) * hours)
    onHour(Math.max(0, Math.min(hours, h)))
  }

  const togglePlay = () => {
    if (!playing && hour >= hours) onHour(0)
    setPlaying((p) => !p)
  }

  const cursorX = s.x(hour)
  const selectedRoute = plan?.routes.find((r) => r.id === props.selectedRouteId) ?? null

  return (
    <Box sx={{
      display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 2,
      '@container (min-width: 760px)': { gridTemplateColumns: 'minmax(0, 1fr) 300px', gap: 3 },
    }}>
      <Box sx={{ minWidth: 0, display: 'grid', gridTemplateRows: 'auto auto auto', alignContent: 'start' }}>
        <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 1.5, flexWrap: 'wrap', pl: `${M.left}px` }}>
          <Typography component="h2" sx={{ fontSize: 18, fontWeight: 600 }}>
            Where each truck is, hour by hour
          </Typography>
          <Typography sx={{ fontSize: 13, color: 'text.secondary' }}>
            Shading shows forecast risk along {selectedRoute ? selectedRoute.name : 'the selected route'}. Hatching marks missing forecasts. The blue line tracks the truck and dots mark time at the destination.
          </Typography>
        </Box>
        <Box ref={ref} sx={{ position: 'relative' }}>
          <svg
            width="100%"
            height={height}
            role="img"
            aria-label={plan ? 'Time–distance chart of every route; use the hour slider below to move through it.' : 'Empty time–distance chart.'}
            onPointerDown={(e) => {
              if (!plan) return
              e.currentTarget.setPointerCapture(e.pointerId)
              setPlaying(false)
              scrubTo(e)
            }}
            onPointerMove={(e) => plan && e.currentTarget.hasPointerCapture(e.pointerId) && scrubTo(e)}
            style={{ display: 'block', touchAction: 'none', cursor: plan ? 'ew-resize' : 'default', userSelect: 'none' }}
          >
            <defs>
              <pattern id="forecast-gap" width="6" height="6" patternUnits="userSpaceOnUse">
                <path d="M-1 1L1 -1 M0 6L6 0 M5 7L7 5" stroke={UNRATED_COLOR} strokeWidth="1" />
              </pattern>
              <clipPath id="plot">
                <rect x={0} y={-6} width={s.plotW} height={s.plotH + 6} />
              </clipPath>
            </defs>
            <g transform={`translate(${M.left},${M.top})`}>
              <Grid plan={plan} s={s} />
              {plan ? (
                <>
                  {selectedRoute && <RiskField plan={plan} route={selectedRoute} s={s} />}
                  <RouteLines plan={plan} selectedId={props.selectedRouteId} s={s} />
                  <line x1={cursorX} x2={cursorX} y1={-8} y2={s.plotH} stroke={ink} strokeWidth={1.5} />
                  {plan.routes.map((route) => {
                    const at = positionAtHour(route, hour)
                    const selected = route.id === props.selectedRouteId
                    return (
                      <circle
                        key={route.id}
                        cx={s.x(Math.min(hour, at.fraction * (route.duration_seconds / 3600)))}
                        cy={s.y(at.mile)}
                        r={selected ? 6 : 4.5}
                        fill={selected ? routeBlue : '#4b5d6e'}
                        stroke="#fff"
                        strokeWidth={2}
                      />
                    )
                  })}
                  <text
                    x={Math.min(Math.max(cursorX, 40), s.plotW - 40)}
                    y={-14}
                    textAnchor="middle"
                    fontFamily={figureFont}
                    fontSize={13}
                    fontWeight={600}
                    fill={ink}
                  >
                    +{hour} h · {formatClock(addHours(plan.departure, hour))}
                  </text>
                </>
              ) : (
                <text x={s.plotW / 2} y={s.plotH / 2} textAnchor="middle" fontSize={14} fill="#4c5d6d">
                  Plan a trip to see the forecast.
                </text>
              )}
            </g>
          </svg>
        </Box>
        <Box sx={{ display: 'grid', gridTemplateColumns: `${M.left}px 1fr ${M.right}px`, alignItems: 'center' }}>
          <IconButton
            onClick={togglePlay}
            disabled={!plan}
            aria-label={playing ? 'Pause' : 'Play through the 48 hours'}
            size="small"
            sx={{ justifySelf: 'start', ml: 0.5, color: '#fff', bgcolor: ink, borderRadius: '3px', '&:hover': { bgcolor: '#2a3d50' }, '&.Mui-disabled': { bgcolor: rule, color: '#fff' } }}
          >
            {playing ? <PauseIcon /> : <PlayIcon />}
          </IconButton>
          <Slider
            value={hour}
            min={0}
            max={hours}
            step={1}
            disabled={!plan}
            onChange={(_, value) => {
              setPlaying(false)
              onHour(value as number)
            }}
            getAriaValueText={(h) => (plan ? `${formatClock(addHours(plan.departure, h))}, ${h} hours after departure` : `${h} hours`)}
            aria-label="Forecast hour"
            marks={Array.from({ length: hours / 6 + 1 }, (_, i) => ({ value: i * 6 }))}
            sx={{
              color: ink,
              height: 4,
              py: 1.5,
              '& .MuiSlider-thumb': { width: 18, height: 18, bgcolor: '#fff', border: `2px solid ${ink}`, '&:hover, &.Mui-focusVisible': { boxShadow: `0 0 0 6px rgb(36 87 166 / 0.18)` } },
              '& .MuiSlider-rail': { bgcolor: rule, opacity: 1 },
              '& .MuiSlider-mark': { bgcolor: '#9aa9b7', height: '8px', width: '1px' },
            }}
          />
        </Box>
      </Box>
      <Box sx={{ minWidth: 0, pt: { md: 0.5 } }}>
        {plan ? (
          <Readout plan={plan} hour={hour} selectedId={props.selectedRouteId} onSelectRoute={props.onSelectRoute} />
        ) : (
          <Typography sx={{ fontSize: 14, color: 'text.secondary' }}>
            Each truck's position and the forecast it meets show here as you move the hour.
          </Typography>
        )}
      </Box>
    </Box>
  )
}
