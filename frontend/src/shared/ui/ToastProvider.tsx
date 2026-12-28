import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'

import styles from './ToastProvider.module.css'
import { ToastContext, type ShowToast } from './toastContext'

const VISIBLE_MS = 4000

type Toast = { id: number; message: string; tone: 'info' | 'danger' }

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([])
  const nextId = useRef(0)
  const timers = useRef(new Set<ReturnType<typeof setTimeout>>())

  useEffect(() => {
    const running = timers.current
    return () => running.forEach(clearTimeout)
  }, [])

  const showToast = useCallback<ShowToast>((message, tone = 'info') => {
    const id = nextId.current++
    setToasts((current) => [...current, { id, message, tone }])
    const timer = setTimeout(() => {
      timers.current.delete(timer)
      setToasts((current) => current.filter((toast) => toast.id !== id))
    }, VISIBLE_MS)
    timers.current.add(timer)
  }, [])

  return (
    <ToastContext value={showToast}>
      {children}
      <div role="status" className={styles.toasts}>
        {toasts.map((toast) => (
          <div key={toast.id} className={`${styles.toast} ${styles[toast.tone]}`}>
            {toast.message}
          </div>
        ))}
      </div>
    </ToastContext>
  )
}
