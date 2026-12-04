import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5180,
    strictPort: true, // backend CORS allows :5180 (5173 is used by another local project)
    // Private remote access through Tailscale (`tailscale serve`): the tailnet name reaches Vite as the Host header.
    allowedHosts: ['.ts.net', 'mishopc'],
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/partlib': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts'],
  },
})
