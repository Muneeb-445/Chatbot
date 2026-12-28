import { useCallback, useEffect, useLayoutEffect, useRef } from 'react'

const NEAR_END = 40

/**
 * Keep the end of a chat in view while it grows, unless the user has scrolled up to read.
 * It goes to the end again when "startAgain" changes.
 */
export function useFollowText(startAgain: string) {
  const box = useRef<HTMLDivElement>(null)
  const following = useRef(true)
  const lastTop = useRef(0)

  const goToEnd = useCallback(() => {
    following.current = true
    if (box.current) box.current.scrollTop = box.current.scrollHeight
  }, [])

  // Another chat opens at its end, and so does a new question
  useLayoutEffect(goToEnd, [goToEnd, startAgain])

  useEffect(() => {
    const element = box.current
    if (!element) return
    const observer = new ResizeObserver(() => {
      if (following.current) goToEnd()
    })
    observer.observe(element)
    if (element.firstElementChild) observer.observe(element.firstElementChild)
    return () => observer.disconnect()
  }, [goToEnd])

  const onScroll = useCallback(() => {
    if (!box.current) return
    const { scrollTop, scrollHeight, clientHeight } = box.current
    if (scrollHeight - scrollTop - clientHeight < NEAR_END) following.current = true
    // Being far from the end is not enough: new text may have come in before this event
    else if (scrollTop < lastTop.current) following.current = false
    lastTop.current = scrollTop
  }, [])

  return { box, onScroll, goToEnd }
}
