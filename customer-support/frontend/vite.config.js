import { defineConfig } from 'vite';

export default defineConfig({
  esbuild: { jsx: 'automatic' },
  server: { port: 5177, strictPort: true, proxy: {
    '/api': 'http://127.0.0.1:8010',
    '/speech': { target: 'http://127.0.0.1:8765', rewrite: path => path.replace(/^\/speech/, '') },
  } },
});
