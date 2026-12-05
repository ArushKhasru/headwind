import { createTheme } from '@mui/material/styles'
import type { Level } from './api/types'

// Train Graph world: slate shell rail, cool paper ground, one route blue, one fixed risk scale.
export const ink = '#1d2b3a'
export const paper = '#eef2f5'
export const routeBlue = '#2457a6'
export const routeBlueHover = '#1d4a8f'
export const muted = '#8a99a8'
export const rule = '#d3dce4'
export const railRule = '#34475a'
export const railText = '#e8eef3'
export const railSoft = '#a9b8c6'

export const LEVEL_COLOR: Record<Level, string> = {
  low: '#0f8b8d',
  moderate: '#c98a12',
  high: '#d9631e',
  severe: '#c2262e',
  no_travel: '#6b1f7a',
}
export const UNRATED_COLOR = '#7d8b98'

export const uiFont = '"Barlow", system-ui, sans-serif'
export const figureFont = '"Barlow Semi Condensed", "Barlow", system-ui, sans-serif'

const shared = {
  shape: { borderRadius: 3 },
  typography: {
    fontFamily: uiFont,
    button: { textTransform: 'none' as const, fontWeight: 600, letterSpacing: 0 },
  },
}

export const theme = createTheme({
  ...shared,
  palette: {
    mode: 'light',
    primary: { main: routeBlue },
    text: { primary: ink, secondary: '#4c5d6d' },
    background: { default: paper, paper: '#ffffff' },
    divider: rule,
  },
  components: {
    MuiPaper: { defaultProps: { elevation: 0 } },
    MuiButtonBase: { defaultProps: { disableRipple: true } },
  },
})

/** The slate rail is its own dark surface; MUI controls inside it use this theme. */
export const railTheme = createTheme({
  ...shared,
  palette: {
    mode: 'dark',
    primary: { main: '#8db0e6', contrastText: ink },
    text: { primary: railText, secondary: railSoft },
    background: { default: ink, paper: '#24374a' },
    divider: railRule,
  },
  components: {
    MuiPaper: { defaultProps: { elevation: 0 } },
    MuiButtonBase: { defaultProps: { disableRipple: true } },
    MuiOutlinedInput: {
      styleOverrides: {
        root: { backgroundColor: '#24374a' },
        notchedOutline: { borderColor: '#465d72' },
      },
    },
  },
})
