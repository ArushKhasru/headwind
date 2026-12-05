import Box from '@mui/material/Box'
import type { Level } from '../api/types'
import { levelLabel } from '../lib/levels'
import { LEVEL_COLOR, UNRATED_COLOR } from '../theme'

/** Unrated is drawn hatched so it never reads as a sixth risk colour. */
function swatchBackground(level: Level | null): string {
  if (level === null) {
    return `repeating-linear-gradient(135deg, ${UNRATED_COLOR} 0 2px, transparent 2px 4px)`
  }
  return LEVEL_COLOR[level]
}

export function LevelSwatch({ level, size = 10 }: { level: Level | null; size?: number }) {
  return (
    <Box
      component="span"
      aria-hidden="true"
      sx={{
        display: 'inline-block',
        flex: 'none',
        width: size,
        height: size,
        borderRadius: '2px',
        background: swatchBackground(level),
        boxShadow: level === null ? `inset 0 0 0 1px ${UNRATED_COLOR}` : 'none',
      }}
    />
  )
}

/** Risk is always a swatch plus its word. */
export function RiskBadge({ level, size = 'medium' }: { level: Level | null; size?: 'small' | 'medium' }) {
  return (
    <Box
      component="span"
      sx={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 0.75,
        whiteSpace: 'nowrap',
        fontWeight: 600,
        fontSize: size === 'small' ? 13 : 14,
        lineHeight: 1.2,
      }}
    >
      <LevelSwatch level={level} size={size === 'small' ? 9 : 11} />
      {levelLabel(level)}
    </Box>
  )
}
