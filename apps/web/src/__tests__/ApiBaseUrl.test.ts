import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiClient, resolveApiBaseUrl } from '@/services/api';

describe('resolveApiBaseUrl', () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it('usa la ruta relativa /api cuando VITE_API_BASE_URL no esta definida', () => {
    vi.stubEnv('VITE_API_BASE_URL', '');
    expect(resolveApiBaseUrl()).toBe('/api');
  });

  it('usa VITE_API_BASE_URL cuando esta definida', () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://api.example');
    expect(resolveApiBaseUrl()).toBe('http://api.example');
  });

  it('conserva /api cuando se configura explicitamente la ruta relativa', () => {
    vi.stubEnv('VITE_API_BASE_URL', '/api');
    expect(resolveApiBaseUrl()).toBe('/api');
  });

  it('el cliente de la API se crea con la base resuelta por entorno', () => {
    expect(apiClient.defaults.baseURL).toBe(resolveApiBaseUrl());
  });
});
