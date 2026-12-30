import { useEffect, useEffectEvent, useRef, useState, type RefObject } from 'react'

import { useMediaQuery } from '@/shared/hooks/useMediaQuery'

/** The visitor asked for less motion: nothing plays by itself, everything is shown finished. */
export const useReducedMotion = () => useMediaQuery('(prefers-reduced-motion: reduce)')

// Without it, everything counts as visible, so that nothing can stay hidden
const canObserve = typeof IntersectionObserver !== 'undefined'
const STEPS = Array.from({ length: 21 }, (_, i) => i / 20)

/** Whether this part of an element is on screen. An element that fills the screen counts too. */
export function useInView(ref: RefObject<Element | null>, part = 0, once = false) {
  const [inView, setInView] = useState(!canObserve)

  useEffect(() => {
    if (!ref.current || !canObserve) return
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries.at(-1)
        if (!entry) return
        const fillsScreen = entry.intersectionRect.height >= window.innerHeight * 0.6
        const visible = entry.isIntersecting && (entry.intersectionRatio >= part || fillsScreen)
        setInView(visible)
        if (visible && once) observer.disconnect()
      },
      { threshold: STEPS },
    )
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [ref, part, once])

  return inView
}

/**
 * Call onEnd after a time. While it is not running, the rest of the time is kept.
 * Every new key starts a new timer.
 */
export function useTimer(key: string, ms: number, running: boolean, onEnd: () => void) {
  const timer = useRef({ key: '', left: 0 })
  const end = useEffectEvent(onEnd)

  useEffect(() => {
    if (timer.current.key !== key) timer.current = { key, left: ms }
    if (!running) return
    const started = performance.now()
    const id = setTimeout(end, timer.current.left)
    return () => {
      clearTimeout(id)
      timer.current.left -= performance.now() - started
    }
  }, [key, ms, running])
}

/** Tell how far an element has crossed the screen: 0 when it enters below, 1 when it left above. */
export function useScrollProgress(
  ref: RefObject<Element | null>,
  enabled: boolean,
  onChange: (progress: number) => void,
) {
  const change = useEffectEvent(onChange)

  useEffect(() => {
    if (!enabled) return
    let frame = 0
    const measure = () => {
      frame = 0
      if (!ref.current) return
      const { top, height } = ref.current.getBoundingClientRect()
      const progress = (window.innerHeight - top) / (window.innerHeight + height)
      change(Math.min(1, Math.max(0, progress)))
    }
    const plan = () => {
      frame ||= requestAnimationFrame(measure)
    }
    measure()
    window.addEventListener('scroll', plan, { passive: true })
    window.addEventListener('resize', plan)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('scroll', plan)
      window.removeEventListener('resize', plan)
    }
  }, [ref, enabled])
}
