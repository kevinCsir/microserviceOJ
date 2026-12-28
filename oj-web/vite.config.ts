import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const apiProxy = { '/api': 'http://127.0.0.1:8000' }

export default defineConfig({
  plugins: [vue()],
  server: { proxy: apiProxy },
  preview: { proxy: apiProxy },
})
