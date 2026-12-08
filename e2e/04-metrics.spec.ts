import { expect, test } from './fixtures';
import { API_URL, switchTab } from './helpers';

test.describe('Metrics Dashboard', () => {
  test('displays model metrics and confusion matrix consistent with GET /metrics', async ({
    page,
    request,
  }) => {
    const apiRes = await request.get(`${API_URL}/metrics`);
    expect(apiRes.status()).toBe(200);
    const metrics = await apiRes.json();

    // Same rule as MetricsDashboard: exact winner name first, then a name containing it,
    // else the first model.
    const winnerName = metrics.winner_model?.toLowerCase();
    const names: string[] = metrics.benchmark_summary.map((m: { model_name: string }) =>
      m.model_name.toLowerCase(),
    );
    let winnerIdx = winnerName ? names.indexOf(winnerName) : -1;
    if (winnerName && winnerIdx === -1) {
      winnerIdx = names.findIndex((name) => name.includes(winnerName));
    }
    const targetIdx = winnerIdx !== -1 ? winnerIdx : 0;
    const model = metrics.benchmark_summary[targetIdx] || metrics.benchmark_summary[0];

    await page.goto('/');
    await switchTab(page, 'Métricas del Modelo');

    await expect(
      page.getByRole('heading', { name: /Panel de Evaluación y Rendimiento ML/i }),
    ).toBeVisible();

    // Winner model must be selected automatically on first load with empty localStorage
    const buttonLabel = model.model_name
      .replace(' (Challenger)', '')
      .replace(' (Baseline)', '');
    await expect(
      page.getByRole('button', { name: buttonLabel, exact: true }),
    ).toHaveClass(/bg-primary/);

    const expectedAccuracy = `${(model.aggregate_metrics.accuracy * 100).toFixed(2)}%`;
    const expectedPrecision = `${(model.class_metrics.spam.precision * 100).toFixed(2)}%`;
    const expectedRecall = `${(model.class_metrics.spam.recall * 100).toFixed(2)}%`;
    const expectedF1Macro = `${(model.aggregate_metrics.f1_macro * 100).toFixed(2)}%`;

    await expect(page.getByText(expectedAccuracy).first()).toBeVisible();
    await expect(page.getByText(expectedPrecision).first()).toBeVisible();
    await expect(page.getByText(expectedRecall).first()).toBeVisible();
    await expect(page.getByText(expectedF1Macro).first()).toBeVisible();

    await expect(page.getByTestId('cell-tn')).toContainText(String(model.confusion_matrix.tn));
    await expect(page.getByTestId('cell-fp')).toContainText(String(model.confusion_matrix.fp));
    await expect(page.getByTestId('cell-fn')).toContainText(String(model.confusion_matrix.fn));
    await expect(page.getByTestId('cell-tp')).toContainText(String(model.confusion_matrix.tp));
  });
});
