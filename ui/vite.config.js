import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const AGENT_URL = process.env.AGENT_URL ?? 'http://127.0.0.1:8000'
const PROXY_URL = process.env.PROXY_URL ?? 'http://127.0.0.1:8002'

/** The browser only talks to this server; it forwards /api/agent and /api/proxy. The db is never reachable. */
const backendRoutes = {
  '/api/agent': { target: AGENT_URL, changeOrigin: true, rewrite: (p) => p.replace(/^\/api\/agent/, '') },
  '/api/proxy': { target: PROXY_URL, changeOrigin: true, rewrite: (p) => p.replace(/^\/api\/proxy/, '') },
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: './',
  server: { port: 5173, proxy: backendRoutes },
  preview: { port: 5173, proxy: backendRoutes },
})
