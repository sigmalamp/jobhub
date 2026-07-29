import { defineConfig } from 'vite'
import { svelte } from '@sveltejs/vite-plugin-svelte'

export default defineConfig({
  plugins: [svelte()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:5174',
    },
  },
  build: {
    // Host TCP stalls responses >~16KB (tcp_wmem default). Keep chunks small.
    chunkSizeWarningLimit: 20,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return
          if (id.includes('/svelte/') || id.includes('\\svelte\\')) return 'svelte'
          return 'vendor'
        },
      },
    },
  },
})
