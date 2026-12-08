import { expect, test } from './fixtures';
import { clearAgentChatIfNeeded, ROUTE_LABELS, switchTab } from './helpers';

test.describe('Agent Chat', () => {
  // These tests assert routes chosen by a live LLM, which is nondeterministic. Retries
  // absorb that variance; a test that only passes on retry is reported as flaky.
  test.describe.configure({ retries: 2 });

  test.setTimeout(90_000);

  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await switchTab(page, 'Asistente');
    await clearAgentChatIfNeeded(page);
  });

  test('example chips populate the composer without auto-sending', async ({ page }) => {
    const composer = page.getByLabel('Mensaje para el asistente');
    const chips = [
      {
        label: 'Analizar SMS sospechoso',
        expected: 'Analiza este SMS: Tu cuenta bancaria fue suspendida',
      },
      {
        label: 'Consultar señales de phishing',
        expected: '¿Qué señales del preprocesamiento ayudan a detectar smishing bancario?',
      },
      {
        label: 'Pedir análisis sin texto',
        expected: '¿Puedes analizar un mensaje por mí?',
      },
      {
        label: 'Tema fuera de alcance',
        expected: '¿Cuál es la receta para hacer paella?',
      },
    ];

    for (const chip of chips) {
      await page.getByRole('button', { name: chip.label }).click();
      await expect(composer).toHaveValue(new RegExp(chip.expected.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')));
    }
  });

  test('analyze route shows verdict card, route badge, and classify_message tool call', async ({
    page,
  }) => {
    await page.getByRole('button', { name: 'Analizar SMS sospechoso' }).click();
    await page.getByRole('button', { name: 'Enviar' }).click();

    const aside = page.locator('aside');
    await expect(aside.getByText(ROUTE_LABELS.analyze, { exact: true })).toBeVisible({
      timeout: 75_000,
    });
    await expect(aside.getByText('classify_message')).toBeVisible();
    await expect(page.getByText('SPAM / Phishing detectado')).toBeVisible();
  });

  test('question route answers with question badge', async ({ page }) => {
    await page.getByRole('button', { name: 'Consultar señales de phishing' }).click();
    await page.getByRole('button', { name: 'Enviar' }).click();

    const aside = page.locator('aside');
    await expect(aside.getByText(ROUTE_LABELS.question, { exact: true })).toBeVisible({
      timeout: 75_000,
    });
  });

  test('missing_info route answers with missing_info badge', async ({ page }) => {
    await page.getByRole('button', { name: 'Pedir análisis sin texto' }).click();
    await page.getByRole('button', { name: 'Enviar' }).click();

    const aside = page.locator('aside');
    await expect(aside.getByText(ROUTE_LABELS.missing_info, { exact: true })).toBeVisible({
      timeout: 75_000,
    });
  });

  test('out_of_scope route answers with out_of_scope badge', async ({ page }) => {
    await page.getByRole('button', { name: 'Tema fuera de alcance' }).click();
    await page.getByRole('button', { name: 'Enviar' }).click();

    const aside = page.locator('aside');
    await expect(aside.getByText(ROUTE_LABELS.out_of_scope, { exact: true })).toBeVisible({
      timeout: 75_000,
    });
  });

  test('multi-turn history supports follow-up question after an analysis', async ({ page }) => {
    test.setTimeout(150_000);

    await page.getByRole('button', { name: 'Analizar SMS sospechoso' }).click();
    await page.getByRole('button', { name: 'Enviar' }).click();

    const aside = page.locator('aside');
    await expect(aside.getByText(ROUTE_LABELS.analyze, { exact: true })).toBeVisible({
      timeout: 75_000,
    });

    const composer = page.getByLabel('Mensaje para el asistente');
    await composer.fill('¿Por qué clasificaste ese mensaje como amenaza y qué debo hacer?');
    await page.getByRole('button', { name: 'Enviar' }).click();

    await expect(aside.getByText(ROUTE_LABELS.question, { exact: true })).toBeVisible({
      timeout: 75_000,
    });
  });
});
