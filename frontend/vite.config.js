import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import escopo from './vite-escopo.js'

// npm run dev: o front em http://localhost:5173 com a API do FastAPI (porta 3012) por trás
export default defineConfig({
  plugins: [escopo(), react()],
  server: { proxy: { '/api': 'http://127.0.0.1:3012' } },
})
