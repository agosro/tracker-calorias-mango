import { useEffect, useState } from 'react'
import { getPreferences, savePreferences, type Theme } from '../shared/api/profile.ts'
import { applyTheme, rememberedTheme } from '../shared/utils/theme.ts'

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(rememberedTheme)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => applyTheme(theme), [theme])

  useEffect(() => {
    getPreferences()
      .then((preferences) => setTheme(preferences.theme))
      // Sin conexión queda el último tema usado
      .catch(() => {})
  }, [])

  async function choose(next: Theme) {
    const previous = theme
    setTheme(next)
    setError(null)
    try {
      await savePreferences({ theme: next })
    } catch {
      setTheme(previous)
      setError('No pude guardar el tema. Probá de nuevo.')
    }
  }

  return { theme, error, choose }
}
