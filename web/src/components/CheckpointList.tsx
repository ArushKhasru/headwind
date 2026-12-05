import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Fragment, useRef, type KeyboardEvent } from 'react'
import type { Route } from '../api/types'
import { formatClock } from '../lib/format'
import { figureFont, railRule, railSoft, uiFont } from '../theme'
import { RiskBadge } from './RiskBadge'
import { CheckpointDetails } from './CheckpointDetails'

const value = (v: number | null, digits: number) => (v === null ? '—' : v.toFixed(digits))

const cell = { px: 0.75, py: 0.75, textAlign: 'right' as const, borderBottom: `1px solid ${railRule}`, whiteSpace: 'nowrap' as const }

/** Every checkpoint on the selected route; choosing one opens it on the map and moves the hour cursor there. */
export function CheckpointList(props: {
  route: Route
  departure: string
  inline: boolean
  selectedIndex: number | null
  onSelect: (index: number) => void
  onClose: () => void
}) {
  const { route } = props
  const selectedRow = useRef<HTMLTableRowElement>(null)
  const keyDown = (event: KeyboardEvent, index: number) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      props.onSelect(index)
    }
  }

  return (
    <Box>
      <Typography component="h3" sx={{ fontSize: 16, fontWeight: 600, mb: 0.75 }}>
        {route.name} checkpoints
        <Box component="span" sx={{ fontWeight: 400, color: railSoft, ml: 1, fontSize: 14 }}>
          {route.checkpoints.length}
        </Box>
      </Typography>
      <Box component="table" sx={{
        width: '100%', borderCollapse: 'collapse', fontFamily: figureFont, fontWeight: 500, fontSize: 14,
        '@media (max-width: 359px)': { '& th, & td:not([colspan])': { px: 0.25 } },
      }}>
        <caption className="visually-hidden">Checkpoint arrival times, risk level and forecast. Select a checkpoint for its details.</caption>
        <Box component="thead" sx={{ '& th': { fontWeight: 500, fontSize: 12, color: railSoft, pb: 0.5 } }}>
          <tr>
            <Box component="th" scope="col" sx={cell}>Mile</Box>
            <Box component="th" scope="col" sx={{ ...cell, textAlign: 'left' }}>Arrives</Box>
            <Box component="th" scope="col" sx={{ ...cell, textAlign: 'left' }}>Risk</Box>
            <Box component="th" scope="col" sx={cell}>Wind<br />mph</Box>
            <Box component="th" scope="col" sx={cell}>Rain<br />in/h</Box>
            <Box component="th" scope="col" sx={{ ...cell, pr: 0.75 }}>Snow<br />in/h</Box>
          </tr>
        </Box>
        <tbody>
          {route.checkpoints.map((checkpoint) => {
            const selected = checkpoint.index === props.selectedIndex
            return (
              <Fragment key={checkpoint.index}>
                <Box
                  component="tr"
                  ref={selected ? selectedRow : undefined}
                  tabIndex={0}
                  aria-selected={selected}
                  onClick={() => props.onSelect(checkpoint.index)}
                  onKeyDown={(e: KeyboardEvent) => keyDown(e, checkpoint.index)}
                  sx={{
                    cursor: 'pointer',
                    bgcolor: selected ? '#2a4157' : 'transparent',
                    '&:hover': { bgcolor: selected ? '#2a4157' : '#24374a' },
                    '&:focus-visible': { outline: '2px solid #8db0e6', outlineOffset: -2 },
                  }}
                >
                  <Box component="td" sx={cell}>{Math.round(checkpoint.mile)}</Box>
                  <Box component="td" sx={{ ...cell, textAlign: 'left' }}>{formatClock(checkpoint.eta)}</Box>
                  <Box component="td" sx={{ ...cell, textAlign: 'left', fontFamily: uiFont }}>
                    <RiskBadge level={checkpoint.level} size="small" />
                    {checkpoint.load_raised_wind && (
                      <Box component="span" sx={{ ml: 0.5, fontSize: 12, color: railSoft }} title="The load raised the wind level">
                        +load
                      </Box>
                    )}
                  </Box>
                  <Box component="td" sx={cell}>{value(checkpoint.weather?.wind_mph ?? null, 0)}</Box>
                  <Box component="td" sx={cell}>{value(checkpoint.weather?.rain_in_per_hr ?? null, 2)}</Box>
                  <Box component="td" sx={{ ...cell, pr: 0.75 }}>{value(checkpoint.weather?.snow_in_per_hr ?? null, 2)}</Box>
                </Box>
                {selected && props.inline && (
                  <tr>
                    <Box component="td" colSpan={6} sx={{ p: 1.5, bgcolor: 'background.paper', fontFamily: uiFont }}>
                      <CheckpointDetails routeName={route.name} checkpoint={checkpoint} departure={props.departure} onClose={() => {
                        selectedRow.current?.focus({ preventScroll: true })
                        props.onClose()
                      }} />
                    </Box>
                  </tr>
                )}
              </Fragment>
            )
          })}
        </tbody>
      </Box>
    </Box>
  )
}
