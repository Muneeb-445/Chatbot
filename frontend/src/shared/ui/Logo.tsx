import styles from './Logo.module.css'

const BUBBLE =
  'M15 3H33A12 12 0 0 1 45 15V27A12 12 0 0 1 33 39H23.5L14.2 45.3C12.9 46.2 11.2 45.3 11.2 43.7V38.4A12 12 0 0 1 3 27V15A12 12 0 0 1 15 3Z'

// Left eye and right eye
const EYES = {
  // A cursor, waiting for a question, and a tick, because it is already done
  ready: ['M17 15.5V26.5', 'M26 22L29.6 25.8L36 17.2'],
  happy: ['M12.5 22.5C14 19.5 19.5 19.5 21 22.5', 'M27 22.5C28.5 19.5 34 19.5 35.5 22.5'],
}

type LogoProps = {
  size?: number
  mood?: keyof typeof EYES
  /** Blinks, and looks to --look-x and --look-y when they are set. */
  alive?: boolean
}

/** The logo is decoration: the name of the app or a title is always next to it. */
export function Logo({ size = 24, mood = 'ready', alive = false }: LogoProps) {
  const [left, right] = EYES[mood]
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true" style={{ flexShrink: 0 }}>
      <path d={BUBBLE} fill="var(--text)" />
      <g
        className={alive ? styles.alive : undefined}
        fill="none"
        stroke="var(--bg)"
        strokeWidth="4.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d={left} />
        <path d={right} />
      </g>
    </svg>
  )
}
