const KEY = 'jobhub-theme'

export type ThemeMode = 'system' | 'light' | 'dark'

export function readTheme(): ThemeMode {
  try {
    const v = localStorage.getItem(KEY)
    if (v === 'light' || v === 'dark' || v === 'system') return v
  } catch {
    /* ignore */
  }
  return 'system'
}

export function applyTheme(mode: ThemeMode): void {
  const root = document.documentElement
  if (mode === 'system') {
    root.removeAttribute('data-theme')
  } else {
    root.setAttribute('data-theme', mode)
  }
  try {
    localStorage.setItem(KEY, mode)
  } catch {
    /* ignore */
  }
}

export function cycleTheme(mode: ThemeMode): ThemeMode {
  const next: ThemeMode = mode === 'system' ? 'dark' : mode === 'dark' ? 'light' : 'system'
  applyTheme(next)
  return next
}

export function themeLabel(mode: ThemeMode): string {
  if (mode === 'dark') return 'Тёмная'
  if (mode === 'light') return 'Светлая'
  return 'Система'
}
