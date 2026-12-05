import Autocomplete from '@mui/material/Autocomplete'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import InputAdornment from '@mui/material/InputAdornment'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { useState, type FormEvent } from 'react'
import type { Place, PlanRequest } from '../api/types'
import { usePlaceSearch } from '../hooks/usePlaceSearch'
import { formatDeparture, localInputToIso, parseLoadLb, toLocalInputValue } from '../lib/format'
import { haversineMiles } from '../lib/geo'
import { railRule, railSoft, routeBlue, routeBlueHover } from '../theme'
import { SwapIcon } from './icons'

const MAX_DAYS_AHEAD = 7
const INTERVALS = [10, 25, 50] as const

function nextHalfHour(): Date {
  const date = new Date(Date.now() + 60 * 60_000)
  date.setMinutes(date.getMinutes() < 30 ? 30 : 60, 0, 0)
  return date
}

function PlaceField(props: { label: string; value: Place | null; onChange: (place: Place | null) => void; error?: string; autoFocus?: boolean }) {
  const [input, setInput] = useState(props.value?.label ?? '')
  const { results, loading, error } = usePlaceSearch(input === props.value?.label ? '' : input)
  const options = props.value && input === props.value.label ? [props.value] : results

  return (
    <Autocomplete<Place>
      options={options}
      value={props.value}
      onChange={(_, place) => props.onChange(place)}
      inputValue={input}
      clearOnBlur={false}
      onInputChange={(_, value, reason) => {
        setInput(value)
        if (reason === 'input' && props.value && value !== props.value.label) props.onChange(null)
      }}
      filterOptions={(x) => x}
      getOptionLabel={(place) => place.label}
      isOptionEqualToValue={(a, b) => a.lat === b.lat && a.lon === b.lon}
      loading={loading}
      loadingText="Searching…"
      noOptionsText={input.trim().length < 3 ? 'Type at least 3 letters' : (error ?? 'No matching places in the US or Canada')}
      autoHighlight
      renderInput={(params) => (
        <TextField {...params} label={props.label} autoFocus={props.autoFocus} size="small" error={Boolean(props.error)} helperText={props.error} />
      )}
    />
  )
}

export function TripForm(props: { trip: PlanRequest | null; onSubmit: (trip: PlanRequest) => void; onCancel?: () => void }) {
  const { trip } = props
  const [origin, setOrigin] = useState<Place | null>(trip?.origin ?? null)
  const [destination, setDestination] = useState<Place | null>(trip?.destination ?? null)
  const [departure, setDeparture] = useState(() => toLocalInputValue(trip ? new Date(trip.departure) : nextHalfHour()))
  const [load, setLoad] = useState(String(trip?.load_lb ?? 40_000))
  const [intervalMiles, setIntervalMiles] = useState<PlanRequest['interval_miles']>(trip?.interval_miles ?? 25)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [swapKey, setSwapKey] = useState(0)

  const validate = (pounds: number | null): Record<string, string> => {
    const next: Record<string, string> = {}
    if (!origin) next.origin = 'Choose a starting place from the list.'
    if (!destination) next.destination = 'Choose a destination from the list.'
    if (origin && destination && haversineMiles([origin.lon, origin.lat], [destination.lon, destination.lat]) < 1) {
      next.destination = 'Destination must be at least a mile from the start.'
    }
    const when = new Date(departure).getTime()
    if (Number.isNaN(when)) next.departure = 'Enter a departure date and time.'
    else if (when < Date.now() - 60 * 60_000) next.departure = "Departure can't be more than an hour ago."
    else if (when > Date.now() + MAX_DAYS_AHEAD * 86_400_000) next.departure = 'Forecasts reach 7 days ahead; pick an earlier time.'
    if (pounds === null) next.load = 'Enter whole pounds from 0 to 80,000.'
    return next
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const pounds = parseLoadLb(load)
    const found = validate(pounds)
    setErrors(found)
    if (Object.keys(found).length || !origin || !destination || pounds === null) return
    props.onSubmit({
      origin,
      destination,
      departure: localInputToIso(departure),
      load_lb: pounds,
      interval_miles: intervalMiles,
    })
  }

  const swap = () => {
    setOrigin(destination)
    setDestination(origin)
    setSwapKey((k) => k + 1) // remount the fields so their typed text follows the swap
  }

  return (
    <Box component="form" noValidate onSubmit={submit} sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 118px', gap: 1.5 }}>
      <Box sx={{ gridColumn: '1 / -1', display: 'grid', gridTemplateColumns: '1fr auto', gap: 1, alignItems: 'center' }}>
        <Box sx={{ display: 'grid', gap: 1.5 }}>
          <PlaceField key={`o${swapKey}`} label="From" value={origin} onChange={setOrigin} error={errors.origin} autoFocus={Boolean(props.onCancel) && swapKey === 0} />
          <PlaceField key={`d${swapKey}`} label="To" value={destination} onChange={setDestination} error={errors.destination} />
        </Box>
        <Tooltip title="Swap start and destination">
          <IconButton onClick={swap} aria-label="Swap start and destination" size="small" sx={{ color: 'text.secondary' }}>
            <SwapIcon />
          </IconButton>
        </Tooltip>
      </Box>

      <TextField
        label="Departure"
        type="datetime-local"
        size="small"
        value={departure}
        onChange={(e) => setDeparture(e.target.value)}
        error={Boolean(errors.departure)}
        helperText={errors.departure ?? formatDeparture(departure)}
        slotProps={{ inputLabel: { shrink: true } }}
        sx={{ '& input::-webkit-calendar-picker-indicator': { filter: 'invert(0.8)' } }}
      />
      <TextField
        label="Load"
        size="small"
        value={load}
        onChange={(e) => setLoad(e.target.value)}
        error={Boolean(errors.load)}
        helperText={errors.load}
        slotProps={{
          htmlInput: { inputMode: 'numeric', 'aria-describedby': 'load-unit' },
          input: { endAdornment: <InputAdornment position="end" id="load-unit">lb</InputAdornment> },
        }}
      />

      <Box sx={{ gridColumn: '1 / -1' }}>
        <Typography id="interval-label" component="div" sx={{ fontSize: 13, color: 'text.secondary', mb: 0.5 }}>
          Check the weather every
        </Typography>
        <ToggleButtonGroup
          exclusive
          fullWidth
          size="small"
          value={intervalMiles}
          onChange={(_, value) => value && setIntervalMiles(value)}
          aria-labelledby="interval-label"
        >
          {INTERVALS.map((miles) => (
            <ToggleButton key={miles} value={miles} sx={{ py: 0.5, fontWeight: 600 }}>
              {miles} mi
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
      </Box>

      <Button
        type="submit"
        variant="contained"
        disableElevation
        sx={{
          gridColumn: '1 / -1',
          py: 1,
          fontSize: 15,
          bgcolor: routeBlue,
          color: '#fff',
          '&:hover': { bgcolor: routeBlueHover },
          '&.Mui-disabled': { bgcolor: railRule, color: railSoft },
        }}
      >
        Plan routes
      </Button>
      {props.onCancel && <Button onClick={props.onCancel} sx={{ gridColumn: '1 / -1' }}>Cancel edits</Button>}
    </Box>
  )
}
