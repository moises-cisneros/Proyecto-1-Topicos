import { expect, test } from './fixtures';

const PHISHING_SMS =
  'URGENTE: Su cuenta bancaria fue suspendida por seguridad. Verifique sus datos ahora en http://banco-seguridad-alerta.com o llame al 800123456.';
const LEGITIMATE_SMS =
  'Hola equipo, les recuerdo que la reunion de avance del proyecto sera manana a las 10:00 en la sala principal.';

test.describe('Message Analyzer & NLP Step Viewer', () => {
  test('rejects empty input with validation error', async ({ page }) => {
    await page.goto('/');

    const textarea = page.getByLabel('Mensaje SMS a Examinar:');
    await textarea.fill('   ');
    await page.getByRole('button', { name: /Ejecutar Diagnóstico de Amenaza/i }).click();

    await expect(
      page.getByText('Por favor, ingrese un mensaje de texto para ejecutar el análisis.'),
    ).toBeVisible();
  });

  test('classifies phishing SMS as spam with risk badge, probability bar, and NLP steps', async ({
    page,
  }) => {
    await page.goto('/');

    const textarea = page.getByLabel('Mensaje SMS a Examinar:');
    await textarea.fill(PHISHING_SMS);
    await page.getByRole('button', { name: /Ejecutar Diagnóstico de Amenaza/i }).click();

    await expect(page.getByText('AMENAZA CONFIRMADA')).toBeVisible();
    await expect(page.getByText(/CRÍTICO|MEDIO/)).toBeVisible();

    const progressBar = page.getByRole('progressbar', {
      name: 'Índice de Probabilidad de Phishing',
    });
    await expect(progressBar).toBeVisible();
    const ariaVal = await progressBar.getAttribute('aria-valuenow');
    expect(Number(ariaVal)).toBeGreaterThanOrEqual(50);

    // Verify NLP Step Viewer steps for the analyzed message
    await expect(
      page.getByText('Normalización y Enmascaramiento de Vectores'),
    ).toBeVisible();
    // Scope to the active NLP step panel: the analyzer's own token chips also show TOKEN_*.
    const stepPanel = page.getByRole('tabpanel');
    await expect(stepPanel).toContainText('TOKEN_URL');
    await expect(stepPanel).toContainText('TOKEN_TEL');

    await page.getByRole('tab', { name: /Tokens/i }).click();
    await expect(page.getByText('Segmentación Léxica Boundary-Safe')).toBeVisible();
    await expect(stepPanel).toContainText('TOKEN_URL');

    await page.getByRole('tab', { name: /Léxico Activo/i }).click();
    await expect(page.getByText('Léxico Depurado con Whitelist de Urgencia')).toBeVisible();

    await page.getByRole('tab', { name: /Morfología/i }).click();
    await expect(page.getByText('Raíces Léxicas Procesadas')).toBeVisible();

    await page.getByRole('tab', { name: /Pesos TF-IDF/i }).click();
    await expect(page.getByText('Ponderación TF-IDF y Factores de Relevancia')).toBeVisible();
    await expect(stepPanel).toContainText(/TOKEN_(URL|TEL)/);
  });

  test('classifies legitimate SMS as ham', async ({ page }) => {
    await page.goto('/');

    const textarea = page.getByLabel('Mensaje SMS a Examinar:');
    await textarea.fill(LEGITIMATE_SMS);
    await page.getByRole('button', { name: /Ejecutar Diagnóstico de Amenaza/i }).click();

    await expect(page.getByText('ORIGEN LEGÍTIMO')).toBeVisible();
    await expect(page.getByText('BAJO', { exact: true })).toBeVisible();
  });
});
