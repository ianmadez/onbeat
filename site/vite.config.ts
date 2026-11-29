import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

// The landing page reuses the app's real preview components and design
// tokens from ../frontend/src, so the demo is always what the app renders.
const app = fileURLToPath(new URL('../frontend/src', import.meta.url))

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@app': app },
    // components in ../frontend must use this site's single React copy
    dedupe: ['react', 'react-dom'],
  },
  server: { fs: { allow: ['..'] } },
})
