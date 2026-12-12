import { defineConfig } from 'vite';
export default defineConfig({
  server: {
    port: 5174, strictPort: true,
    proxy: {
      '/api': 'http://127.0.0.1:8002',
      '/speech': {
        target: 'http://127.0.0.1:8765',
        rewrite: path => path.replace(/^\/speech/, ''),
      },
    },
  },
});
