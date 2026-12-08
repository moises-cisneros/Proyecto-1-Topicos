import path from 'node:path';
import { expect, test } from './fixtures';

const BATCH_CSV_PATH = path.resolve(process.cwd(), 'resources/example/batch_samples.csv');

test.describe('Batch CSV Analyzer', () => {
  test('uploads batch_samples.csv and displays summary KPIs and per-row results', async ({
    page,
  }) => {
    await page.goto('/');

    await page.getByRole('button', { name: /Auditoría Masiva \(\.CSV\)/i }).click();
    await expect(
      page.getByRole('heading', { name: /Ingesta Masiva de Datasets y Archivos CSV/i }),
    ).toBeVisible();

    await page.getByLabel('Archivo CSV').setInputFiles(BATCH_CSV_PATH);
    await expect(page.getByText('batch_samples.csv')).toBeVisible();

    await page.getByRole('button', { name: /Ejecutar Clasificación de Lote/i }).click();

    // Summary KPIs
    await expect(page.getByText('Total Evaluados')).toBeVisible();
    await expect(page.getByText('Amenazas Phishing / Spam')).toBeVisible();
    await expect(page.getByText('Comunicaciones Legítimas')).toBeVisible();
    await expect(page.getByText('Todos (10)')).toBeVisible();

    // Table rows rendered (scope to visible table since other tabs remain mounted in DOM)
    const rows = page.locator('table:visible tbody tr');
    await expect(rows).toHaveCount(10);
  });

  test('rejects an invalid non-csv file with an error message', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: /Auditoría Masiva \(\.CSV\)/i }).click();

    await page.getByLabel('Archivo CSV').setInputFiles({
      name: 'invalid_payload.txt',
      mimeType: 'text/plain',
      buffer: Buffer.from('not a csv'),
    });

    await expect(page.getByRole('alert')).toHaveCount(1);
    await expect(page.getByRole('alert')).toContainText(
      'El archivo seleccionado debe tener extensión .csv',
    );
  });
});
