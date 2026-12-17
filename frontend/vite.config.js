import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 開發模式將 /api 代理到後端；建置產物供 FastAPI 直接服務
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8700'
    }
  }
})
