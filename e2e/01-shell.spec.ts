import { expect, test } from './fixtures';
import { switchTab } from './helpers';

test.describe('Shell & Navigation', () => {
  test('loads header, switches all four tabs, persists active tab and theme across reload', async ({
    page,
  }) => {
    await page.goto('/');

    await expect(
      page.getByRole('heading', {
        name: /SMS Sentinel — Security Operations & Threat Gateway/i,
      }),
    ).toBeVisible();

    // Default tab: analyzer
    await expect(
      page.getByRole('heading', { name: /Pasarela de Detección de Phishing y Spam/i }),
    ).toBeVisible();

    // Switch to metrics
    await switchTab(page, 'Métricas del Modelo');
    await expect(
      page.getByRole('heading', { name: /Panel de Evaluación y Rendimiento ML/i }),
    ).toBeVisible();

    // Switch to history
    await switchTab(page, 'Registro de Incidentes');
    await expect(
      page.getByRole('heading', { name: /Registro de Actividad y Amenazas/i }),
    ).toBeVisible();

    // Switch to agent and verify localStorage persistence across reload
    await switchTab(page, 'Asistente');
    await expect(page.getByRole('heading', { name: 'Asistente', exact: true })).toBeVisible();

    await page.reload();
    await expect(page.getByRole('heading', { name: 'Asistente', exact: true })).toBeVisible();

    // Theme toggle switches light/dark and persists across reload
    const toLightBtn = page.getByRole('button', { name: 'Cambiar a modo claro' });
    await expect(toLightBtn).toBeVisible();
    await toLightBtn.click();

    await expect(page.locator('html')).toHaveClass(/light/);
    await expect(page.locator('body')).toHaveClass(/theme-light/);
    await expect(page.getByRole('button', { name: 'Cambiar a modo oscuro' })).toBeVisible();

    await page.reload();
    await expect(page.locator('html')).toHaveClass(/light/);
    await expect(page.getByRole('button', { name: 'Cambiar a modo oscuro' })).toBeVisible();

    // Toggle back to dark
    await page.getByRole('button', { name: 'Cambiar a modo oscuro' }).click();
    await expect(page.locator('html')).not.toHaveClass(/light/);
  });
});
