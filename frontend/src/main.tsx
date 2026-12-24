import '@fontsource-variable/bricolage-grotesque'
import '@fontsource-variable/figtree'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { App } from './app/App.tsx'
import { AuthGate } from './app/AuthGate.tsx'
import { applyTheme, rememberedTheme } from './shared/utils/theme.ts'

// Se aplica antes de dibujar, para que no parpadee con los colores del otro tema
applyTheme(rememberedTheme())

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AuthGate>
      <App />
    </AuthGate>
  </StrictMode>,
)
