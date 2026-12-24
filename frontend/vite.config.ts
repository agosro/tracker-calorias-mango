import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

// https://vite.dev/config/
export default defineConfig({
  // DEMO=true publica la versión de demostración, igual que en el backend
  define: { 'import.meta.env.VITE_DEMO': JSON.stringify(process.env.DEMO ?? '') },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'Tracker de calorías',
        short_name: 'Tracker',
        lang: 'es',
        display: 'standalone',
        // El fondo del tema crema, para la pantalla de carga
        background_color: '#fefcee',
        theme_color: '#fefcee',
        icons: [
          { src: '/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icon-512.png', sizes: '512x512', type: 'image/png' },
          {
            src: '/icon-maskable-512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable',
          },
        ],
      },
    }),
  ],
})
