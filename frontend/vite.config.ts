/** Vite 构建与代理配置：开发期把 /api 转发到 FastAPI 服务。 */
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 28418,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:28417',
        changeOrigin: true,
      },
    },
  },
})
