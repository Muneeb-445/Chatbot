import { createContext, useContext } from 'react'

export type ShowToast = (message: string, tone?: 'info' | 'danger') => void

export const ToastContext = createContext<ShowToast | null>(null)

/** Show a short message at the bottom of the page. */
export function useToast(): ShowToast {
  const showToast = useContext(ToastContext)
  if (!showToast) throw new Error('useToast needs a ToastProvider above it.')
  return showToast
}
