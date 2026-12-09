import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const backend = 'http://localhost:8000'

// /api и /auth проксируются на FastAPI (логин лежит в /auth/login)
export default defineConfig({
  plugins: [react()],
  server: { host: '0.0.0.0', port: 5173, proxy: { '/api': backend, '/auth': backend } },
  preview: { host: '0.0.0.0', port: 5173, proxy: { '/api': backend, '/auth': backend } },
})
