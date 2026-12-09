/// <reference types="vitest/config" />
import path from 'path'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { tanstackRouter } from '@tanstack/router-plugin/vite'

// Las variables se leen de aplicacion/.env (el mismo para api/ y web/) (un solo .env para todo).
// Al navegador solo llegan las que empiezan por VITE_ (p. ej. VITE_API_URL); las
// contraseñas de Oracle nunca se incluyen en el bundle.
const envDir = path.resolve(import.meta.dirname, '..')

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, envDir, '')
  return {
    envDir,
    plugins: [
      tanstackRouter({ target: 'react', autoCodeSplitting: true }),
      react(),
      tailwindcss(),
    ],
    resolve: {
      alias: { '@': path.resolve(import.meta.dirname, './src') },
    },
    server: { port: Number(env.LX_REACT_WEB_PORT ?? 5273), strictPort: true },
    test: { environment: 'node', include: ['src/**/*.test.ts'] },
  }
})
