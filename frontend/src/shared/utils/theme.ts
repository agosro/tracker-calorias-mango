import type { Theme } from '../api/profile.ts'

const KEY = 'theme'
const LIGHT_KEY = 'light-theme'

export function applyTheme(theme: Theme) {
  const root = document.documentElement
  root.dataset.theme = theme
  localStorage.setItem(KEY, theme)
  if (theme !== 'dark') localStorage.setItem(LIGHT_KEY, theme)
  // La barra del navegador toma el color de fondo del tema
  const background = getComputedStyle(root).getPropertyValue('--bg')
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', background)
}

/** El último tema usado en este dispositivo. El que vale es el guardado en la cuenta. */
export function rememberedTheme(): Theme {
  const saved = localStorage.getItem(KEY)
  return saved === 'green' || saved === 'dark' ? saved : 'cream'
}

/** El tema claro al que se vuelve desde el oscuro. */
export function lightTheme(): Theme {
  return localStorage.getItem(LIGHT_KEY) === 'green' ? 'green' : 'cream'
}
