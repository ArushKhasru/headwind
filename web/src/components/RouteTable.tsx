import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { KeyboardEvent } from 'react'
import type { Plan, Route } from '../api/types'
import { formatDuration } from '../lib/format'
import { figureFont, railRule, railSoft, routeBlue } from '../theme'
import { LevelSwatch } from './RiskBadge'

export function RouteChip({ route, selected }: { route: Pick<Route, 'id'>; selected: boolean }) {
  return (
    <Box
      component="span"
      sx={{
        display: 'inline-grid',
        placeItems: 'center',
        flex: 'none',
        width: 22,
        height: 22,
        borderRadius: '2px',
        fontWeight: 700,
        fontSize: 13,
        color: '#fff',
        bgcolor: selected ? routeBlue : '#4b5d6e',
      }}
    >
      <span className="visually-hidden">Route </span>{route.id}
    </Box>
  )
}

const miles = (value: number) => (value === 0 ? '0' : value < 1 ? '<1' : Math.round(value).toString())

const cell = { px: 0.75, py: 1, textAlign: 'right' as const, borderBottom: `1px solid ${railRule}` }

export function RouteTable(props: { plan: Plan; selectedId: string | null; onSelect: (id: string) => void }) {
  const { plan } = props
  const recommended = plan.recommendation.route_id

  const keyDown = (event: KeyboardEvent, id: string) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      props.onSelect(id)
    }
  }

  return (
    <Box>
      <Box
        component="table"
        sx={{
          width: '100%', borderCollapse: 'collapse', fontFamily: figureFont, fontWeight: 500, fontSize: 14, fontVariantNumeric: 'tabular-nums',
          '@media (max-width: 359px)': { '& th, & td': { px: 0.25 } },
        }}
      >
        <caption className="visually-hidden">Routes compared by risk miles, average risk and time. Select a row to show it on the map.</caption>
        <Box component="thead" sx={{ '& th': { fontWeight: 500, fontSize: 12, color: railSoft, lineHeight: 1.2, verticalAlign: 'bottom' } }}>
          <tr>
            <Box component="th" colSpan={3} sx={{ borderBottom: 0 }} />
            <Box component="th" colSpan={3} scope="colgroup" sx={{ ...cell, py: 0.25, textAlign: 'center', borderBottom: `1px solid ${railRule}` }}>
              Miles at
            </Box>
            <Box component="th" sx={{ borderBottom: 0 }} />
          </tr>
          <tr>
            <Box component="th" scope="col" sx={{ ...cell, textAlign: 'left', pl: 0.75 }}>Route</Box>
            <Box component="th" scope="col" sx={cell}>Time</Box>
            <Box component="th" scope="col" sx={cell}>Miles</Box>
            <Box component="th" scope="col" sx={cell}>No Travel</Box>
            <Box component="th" scope="col" sx={cell}>Severe</Box>
            <Box component="th" scope="col" sx={cell}>High</Box>
            <Box component="th" scope="col" sx={{ ...cell, pr: 0.75 }} title="Average risk, 0 (Low) to 4 (No Travel)">Avg</Box>
          </tr>
        </Box>
        <tbody>
          {plan.routes.map((route) => {
            const selected = route.id === props.selectedId
            return (
              <Box
                component="tr"
                key={route.id}
                tabIndex={0}
                aria-selected={selected}
                onClick={() => props.onSelect(route.id)}
                onKeyDown={(e: KeyboardEvent) => keyDown(e, route.id)}
                sx={{
                  cursor: 'pointer',
                  bgcolor: selected ? '#2a4157' : 'transparent',
                  '&:hover': { bgcolor: selected ? '#2a4157' : '#24374a' },
                  '&:focus-visible': { outline: '2px solid #8db0e6', outlineOffset: -2 },
                }}
              >
                <Box component="th" scope="row" sx={{ ...cell, textAlign: 'left', pl: 0.75, fontFamily: 'inherit', fontWeight: 600 }}>
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, whiteSpace: 'nowrap' }}>
                    <RouteChip route={route} selected={selected} />
                    {route.id === recommended && route.risk?.worst_level !== 'no_travel' ? 'Best' : route.source === 'detour' ? 'Detour' : ''}
                  </Box>
                </Box>
                <Box component="td" sx={cell}>{formatDuration(route.duration_seconds)}</Box>
                <Box component="td" sx={cell}>{Math.round(route.length_miles)}</Box>
                {route.risk ? (
                  <>
                    <Box component="td" sx={cell}>
                      {route.risk.worst_level === 'no_travel' && route.risk.miles_by_level.no_travel === 0
                        ? '<0.1'
                        : miles(route.risk.miles_by_level.no_travel)}
                    </Box>
                    <Box component="td" sx={cell}>{miles(route.risk.miles_by_level.severe)}</Box>
                    <Box component="td" sx={cell}>{miles(route.risk.miles_by_level.high)}</Box>
                    <Box component="td" sx={{ ...cell, pr: 0.75 }}>{route.risk.average_risk.toFixed(2)}</Box>
                  </>
                ) : (
                  <Box component="td" colSpan={4} sx={{ ...cell, pr: 0.75, textAlign: 'left' }}>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, color: railSoft }}>
                      <LevelSwatch level={null} />
                      Unrated: forecast gap
                    </Box>
                  </Box>
                )}
              </Box>
            )
          })}
        </tbody>
      </Box>
      <Typography sx={{ mt: 1, fontSize: 13, color: railSoft }}>
        Ranked by No Travel miles, then Severe, High, average risk, and time.
      </Typography>
    </Box>
  )
}
