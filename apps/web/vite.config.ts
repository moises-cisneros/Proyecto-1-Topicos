import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

// https://vitejs.dev/config/
export default defineConfig(({ mode, command }) => {
  // Single source of truth: the .env file at the monorepo root (VITE_* are exposed to the client).
  const envDir = path.resolve(__dirname, '../..');
  const env = loadEnv(mode, envDir, '');

  // The backend target for the '/api' proxy comes from API_PROXY_TARGET; without it no proxy is configured.
  if (!env.API_PROXY_TARGET && command === 'serve') {
    console.warn(
      '[vite] API_PROXY_TARGET no está definida en .env: las llamadas a /api no tendrán proxy y fallarán.',
    );
  }
  const proxy = env.API_PROXY_TARGET
    ? {
        '/api': {
          target: env.API_PROXY_TARGET,
          changeOrigin: true,
          rewrite: (p: string) => p.replace(/^\/api/, ''),
        },
      }
    : undefined;

  return {
    envDir,
    plugins: [react()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
        '@resources': path.resolve(__dirname, '../../resources'),
      },
    },
    server: {
      port: 3090,
      host: true,
      proxy,
    },
    preview: {
      port: 3090,
      host: true,
      proxy,
    },
  };
});
