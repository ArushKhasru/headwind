import Box from '@mui/material/Box'
import IconButton from '@mui/material/IconButton'
import Typography from '@mui/material/Typography'
import type { Checkpoint } from '../api/types'
import { formatClock, formatNumber, hoursBetween } from '../lib/format'
import { figureFont } from '../theme'
import { CloseIcon } from './icons'
import { RiskBadge } from './RiskBadge'

const DRIVER_WORD = { wind: 'Wind', rain: 'Rain', snow: 'Snow' } as const

function why(checkpoint: Checkpoint): string {
  if (checkpoint.level === null) return 'Part of the forecast is missing here, so this checkpoint is not rated.'
  if (checkpoint.drivers.length === 0) return 'Wind, rain and snow are all in the Low band.'
  const names = checkpoint.drivers.map((d) => DRIVER_WORD[d]).join(' and ')
  const load = checkpoint.load_raised_wind ? ' The load weight raised the wind level.' : ''
  return `${names} set${checkpoint.drivers.length === 1 ? 's' : ''} this level.${load}`
}

/** The data behind one checkpoint's level: when the truck gets there and the forecast for that hour. */
export function CheckpointDetails(props: { routeName: string; checkpoint: Checkpoint; departure: string; onClose: () => void }) {
  const { checkpoint } = props
  const weather = checkpoint.weather
  const rows: [string, string][] = [
    ['Wind', formatNumber(weather?.wind_mph ?? null, 0, 'mph')],
    ['Gusts', formatNumber(weather?.gust_mph ?? null, 0, 'mph')],
    ['Rain', formatNumber(weather?.rain_in_per_hr ?? null, 2, 'in/h')],
    ['Snow', formatNumber(weather?.snow_in_per_hr ?? null, 2, 'in/h')],
  ]

  return (
    <Box sx={{ display: 'grid', gap: 1, minWidth: 220 }}>
      <Box sx={{ display: 'grid', gridTemplateColumns: '1fr auto', alignItems: 'start', gap: 1 }}>
        <Box>
          <Typography component="h3" sx={{ fontSize: 16, fontWeight: 700, lineHeight: 1.2 }}>
            {props.routeName} · mile {Math.round(checkpoint.mile)}
          </Typography>
          <Typography sx={{ fontSize: 14, color: 'text.secondary' }}>
            Arrives {formatClock(checkpoint.eta)} (+{hoursBetween(props.departure, checkpoint.eta).toFixed(1)} h)
          </Typography>
        </Box>
        <IconButton onClick={props.onClose} aria-label="Close checkpoint details" size="small" sx={{ mt: -0.5, mr: -0.75, color: 'text.secondary' }}>
          <CloseIcon />
        </IconButton>
      </Box>
      <RiskBadge level={checkpoint.level} />
      <Typography sx={{ fontSize: 14 }}>{why(checkpoint)}</Typography>
      <Box component="dl" sx={{ m: 0, display: 'grid', gridTemplateColumns: 'auto 1fr', columnGap: 2, rowGap: 0.25, fontSize: 14 }}>
        {rows.map(([label, text]) => (
          <Box key={label} sx={{ display: 'contents' }}>
            <Box component="dt" sx={{ color: 'text.secondary' }}>{label}</Box>
            <Box component="dd" sx={{ m: 0, textAlign: 'right', fontFamily: figureFont, fontWeight: 600 }}>{text}</Box>
          </Box>
        ))}
      </Box>
      <Typography sx={{ fontSize: 12, color: 'text.secondary' }}>
        {weather ? `Forecast for ${formatClock(weather.forecast_time)}, the hour nearest the truck's arrival.` : 'No forecast for this hour.'}
      </Typography>
    </Box>
  )
}
