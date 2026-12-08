import { expect, test } from './fixtures';
import { API_URL, switchTab } from './helpers';

test.describe('History & Audit Table', () => {
  test('persists analyzed SMS in GET /history, shows it in audit table, and loads it back into analyzer', async ({
    page,
    request,
  }) => {
    const uniqueToken = `E2E-${Date.now()}`;
    const testSms = `Aviso de prueba ${uniqueToken}: su cuenta requiere verificacion urgente en http://ejemplo-e2e.com`;

    await page.goto('/');

    await page.getByLabel('Mensaje SMS a Examinar:').fill(testSms);
    await page.getByRole('button', { name: /Ejecutar Diagnóstico de Amenaza/i }).click();
    await expect(page.getByText(/AMENAZA CONFIRMADA|ORIGEN LEGÍTIMO/)).toBeVisible();

    // Verify persistence via GET /history: the record is on the newest page. It is found
    // by its unique token so a concurrent write (an exam run, the agent) cannot break it.
    const historyRes = await request.get(`${API_URL}/history?limit=10&offset=0`);
    expect(historyRes.status()).toBe(200);
    const historyJson = await historyRes.json();
    const messages = historyJson.records.map((r: { message_text: string }) => r.message_text);
    expect(messages).toContain(testSms);

    // Switch to history tab and refresh
    await switchTab(page, 'Registro de Incidentes');
    await page.getByRole('button', { name: /Refrescar Historial/i }).click();

    // Only the visible table: the analyzer tab keeps its hidden NLP tables in the DOM.
    const targetRow = page.locator('table:visible tbody tr').filter({ hasText: uniqueToken });
    await expect(targetRow).toHaveCount(1);
    await expect(targetRow).toBeVisible();

    // Load back into analyzer
    await targetRow.getByRole('button', { name: 'Inspeccionar en el analizador' }).click();

    await expect(
      page.getByRole('heading', { name: /Pasarela de Detección de Phishing y Spam/i }),
    ).toBeVisible();
    await expect(page.getByLabel('Mensaje SMS a Examinar:')).toHaveValue(testSms);
  });
});
