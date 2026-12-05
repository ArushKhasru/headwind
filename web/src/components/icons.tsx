import type { SVGProps } from 'react'

// One small authored set: 20px grid, 1.75 stroke, round joins.
function Icon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      {...props}
    />
  )
}

export const PlayIcon = () => (
  <Icon>
    <path d="M6.5 4.5v11l9-5.5z" fill="currentColor" />
  </Icon>
)

export const PauseIcon = () => (
  <Icon>
    <path d="M7 4.5v11M13 4.5v11" strokeWidth={2.5} />
  </Icon>
)

export const SwapIcon = () => (
  <Icon>
    <path d="M6 3.5v13M3 6.5l3-3 3 3M14 16.5v-13M11 13.5l3 3 3-3" />
  </Icon>
)

export const WarningIcon = () => (
  <Icon>
    <path d="M10 3.2 17.4 16H2.6z" />
    <path d="M10 8v3.6M10 13.6v.1" />
  </Icon>
)

export const CloseIcon = () => (
  <Icon>
    <path d="M5 5l10 10M15 5 5 15" />
  </Icon>
)
