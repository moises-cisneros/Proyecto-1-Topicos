import { expect, type Page } from '@playwright/test';

export const API_URL = process.env.E2E_API_URL || 'http://localhost:8090';
export const AGENT_URL = process.env.E2E_AGENT_URL || 'http://localhost:8091';

export type TabLabel =
  | 'Escáner de Amenazas'
  | 'Métricas del Modelo'
  | 'Registro de Incidentes'
  | 'Asistente';

export const ROUTE_LABELS: Record<string, string> = {
  analyze: 'Análisis',
  question: 'Pregunta',
  missing_info: 'Datos faltantes',
  out_of_scope: 'Fuera de alcance',
  tool_error: 'Fallo de herramienta',
  fallback: 'Respaldo',
};

export async function switchTab(page: Page, label: TabLabel): Promise<void> {
  await page.getByRole('navigation').getByRole('button', { name: label }).click();
}

export async function clearAgentChatIfNeeded(page: Page): Promise<void> {
  const clearBtn = page.getByRole('button', { name: 'Limpiar' });
  if (await clearBtn.isEnabled()) {
    await clearBtn.click();
    await page.getByRole('button', { name: 'Confirmar' }).click();
    await expect(page.getByRole('dialog')).toBeHidden();
  }
}
