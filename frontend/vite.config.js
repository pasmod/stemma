import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const apiHost = process.env.API_HOST || 'localhost'
const apiPort = process.env.API_PORT || '47291'
const apiTarget = `http://${apiHost}:${apiPort}`

export default defineConfig({
  base: './',
  plugins: [react()],
  build: {
    outDir: 'dist',
  },
  server: {
    host: '0.0.0.0',
    allowedHosts: true,
    port: process.env.PORT ? Number(process.env.PORT) : 47292,
    strictPort: false,
    proxy: {
      '/api': { target: apiTarget, changeOrigin: true },
      '/health': { target: apiTarget, changeOrigin: true },
      '/data': { target: apiTarget, changeOrigin: true },
    },
  },
})
