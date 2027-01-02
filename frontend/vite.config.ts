import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// Hors mode test : configuration inchangée (aucun proxy).
// Mode test explicite (VITE_TEST_MODE=1, lu via loadEnv comme
// import.meta.env dans App.tsx) : /api -> service interne 'backend'
// du compose de test, sans publication hôte dans le brouillon.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const isTestMode = env.VITE_TEST_MODE === '1'
  const proxy = isTestMode
    ? { '/api': { target: 'http://backend:8000', changeOrigin: true, rewrite: (p: string) => p.replace(/^\/api/, '') } }
    : undefined
  return {
    plugins: [react()],
    server: {
      port: 5173,
      host: '0.0.0.0',
      allowedHosts: ['frontend', 'host.docker.internal', 'localhost', 'budget.local', 'api.budget.local'],
      ...(proxy ? { proxy } : {}),
    },
    preview: {
      port: 4173,
      host: '127.0.0.1',
      allowedHosts: ['127.0.0.1'],
      ...(proxy ? { proxy } : {}),
    },
  }
})
