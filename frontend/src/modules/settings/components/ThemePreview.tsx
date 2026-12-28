import type { Theme } from '@/shared/lib/theme'

// Fixed colours, the only ones outside tokens.css: each preview shows its own theme, not the current one
const LIGHT = {
  page: '#ffffff',
  side: '#f4f4f5',
  line: '#d4d4d8',
  name: '#18181b',
  faint: '#d4d4d8',
  text: '#52525b',
}
const DARK = {
  page: '#0a0a0a',
  side: '#18181b',
  line: '#27272a',
  name: '#ededed',
  faint: '#3f3f46',
  text: '#a1a1aa',
}

function Page({ colours: c }: { colours: typeof LIGHT }) {
  return (
    <>
      <rect width="217" height="130" fill={c.page} />
      <rect width="60" height="130" fill={c.side} />
      <rect x="60" width="1" height="130" fill={c.line} />
      <rect x="11" y="13" width="27" height="7" rx="3.5" fill={c.name} />
      <rect x="11" y="35" width="38" height="5" rx="2.5" fill={c.faint} />
      <rect x="11" y="49" width="32" height="5" rx="2.5" fill={c.faint} />
      <rect x="130" y="22" width="70" height="19" rx="5" fill={c.faint} />
      <rect x="76" y="57" width="97" height="5" rx="2.5" fill={c.text} />
      <rect x="76" y="70" width="76" height="5" rx="2.5" fill={c.text} />
      <rect x="76" y="100" width="125" height="19" rx="5" fill={c.side} stroke={c.faint} />
    </>
  )
}

/** A small drawing of the app in one theme. System is half light and half dark. */
export function ThemePreview({ theme }: { theme: Theme }) {
  return (
    <svg viewBox="0 0 217 130" aria-hidden="true" style={{ display: 'block', width: '100%' }}>
      <Page colours={theme === 'dark' ? DARK : LIGHT} />
      {theme === 'system' && (
        // An inner <svg> cuts off what is outside its box
        <svg x="108" width="109" height="130" viewBox="108 0 109 130">
          <Page colours={DARK} />
        </svg>
      )}
    </svg>
  )
}
