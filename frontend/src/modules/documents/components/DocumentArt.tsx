import styles from './DocumentArt.module.css'

// Width of each line, and the space above the second paragraph
const LINES = [
  { y: 71, width: 93 },
  { y: 84, width: 102 },
  { y: 97, width: 85 },
  { y: 123, width: 98 },
  { y: 136, width: 102 },
  { y: 149, width: 59 },
]

/** Drawn pages, the same for every PDF. Not a picture of the real one. */
export function DocumentArt() {
  return (
    <div className={styles.art}>
      <svg width="160" height="215" viewBox="0 0 160 215" aria-hidden="true">
        <rect x="13" y="22" width="135" height="189" rx="6" className={styles.page} transform="rotate(4.5 80 116)" />
        <rect x="13" y="28" width="135" height="189" rx="6" className={styles.page} />
        <rect x="30" y="48" width="47" height="8" rx="3" className={styles.title} />
        {LINES.map(({ y, width }) => (
          <rect key={y} x="30" y={y} width={width} height="4" rx="2" className={styles.line} />
        ))}
      </svg>
    </div>
  )
}
