import { useEffect, useState } from 'react'

/** 'dark' or 'light' as actually shown: an explicit data-theme wins, else the OS setting. */
export function resolveTheme(): 'dark' | 'light' {
  const explicit = document.documentElement.getAttribute('data-theme')
  if (explicit === 'dark' || explicit === 'light') return explicit
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function useResolvedTheme(): 'dark' | 'light' {
  const [theme, setTheme] = useState(resolveTheme)
  useEffect(() => {
    const update = () => setTheme(resolveTheme())
    const observer = new MutationObserver(update)
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    const media = typeof window.matchMedia === 'function' ? window.matchMedia('(prefers-color-scheme: dark)') : null
    media?.addEventListener?.('change', update)
    return () => { observer.disconnect(); media?.removeEventListener?.('change', update) }
  }, [])
  return theme
}
