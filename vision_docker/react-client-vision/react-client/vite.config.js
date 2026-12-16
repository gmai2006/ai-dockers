import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// npm run dev: /api goes to the gateway's published port on the host
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:10010',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
});
