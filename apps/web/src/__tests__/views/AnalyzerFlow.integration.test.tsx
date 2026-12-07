import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { App } from '@/App';
import * as api from '@/services/api';

vi.mock('@/services/api', async () => {
  const actual = await vi.importActual<typeof import('@/services/api')>('@/services/api');
  return {
    ...actual,
    predictMessage: vi.fn(),
    debugNLP: vi.fn(),
    getMetrics: vi.fn(),
    getHistory: vi.fn(),
  };
});

describe('Flujo integrado Analizador -> Resultado -> Inspector NLP', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.clearAllMocks();

    vi.mocked(api.getMetrics).mockResolvedValue({
      timestamp: '2026-12-06T00:00:00Z',
      winner_model: 'LogisticRegression',
      hyperparameter_tuning: {},
      benchmark_summary: [
        {
          model_name: 'LogisticRegression',
          confusion_matrix: {
            tn: 958,
            fp: 7,
            fn: 12,
            tp: 138,
            matrix: [
              [958, 7],
              [12, 138],
            ],
          },
          rates: { false_positive_rate: 0.0073, false_negative_rate: 0.08 },
          class_metrics: {
            ham: { precision: 0.988, recall: 0.993, f1_score: 0.99, support: 965 },
            spam: { precision: 0.952, recall: 0.92, f1_score: 0.936, support: 150 },
          },
          aggregate_metrics: { accuracy: 0.983, f1_macro: 0.963, f1_weighted: 0.983 },
          training_duration_seconds: 1.4,
        },
      ],
    });
    vi.mocked(api.getHistory).mockResolvedValue({
      total: 0,
      limit: 10,
      offset: 0,
      records: [],
    });
  });

  it('permite analizar un mensaje, ver el veredicto y abrir automáticamente el inspector NLP', async () => {
    const smsText = 'Su tarjeta fue suspendida, verifique en http://banco-falso.test';

    vi.mocked(api.predictMessage).mockResolvedValueOnce({
      label: 'spam',
      spam_probability: 0.975,
      ham_probability: 0.025,
      risk_level: 'CRÍTICO',
      latency_ms: 9.4,
      detected_tokens: ['TOKEN_URL'],
    });

    vi.mocked(api.debugNLP).mockResolvedValueOnce({
      original: smsText,
      normalized: 'su tarjeta fue suspendida verifique en TOKEN_URL',
      tokens: ['su', 'tarjeta', 'fue', 'suspendida', 'verifique', 'en', 'TOKEN_URL'],
      no_stopwords: ['tarjeta', 'suspendida', 'verifique', 'TOKEN_URL'],
      stemmed_or_lemmatized: ['tarjet', 'suspend', 'verif', 'TOKEN_URL'],
      tfidf_top_features: [{ feature: 'TOKEN_URL', weight: 0.91 }],
    });

    render(<App />);

    fireEvent.change(screen.getByLabelText('Mensaje SMS a Examinar:'), {
      target: { value: smsText },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Ejecutar Diagnóstico de Amenaza' }));

    await waitFor(() => {
      expect(screen.getByText('AMENAZA CONFIRMADA')).toBeInTheDocument();
    });

    await waitFor(() => {
      expect(api.debugNLP).toHaveBeenCalledWith(smsText);
      expect(
        screen.getByText('su tarjeta fue suspendida verifique en TOKEN_URL'),
      ).toBeInTheDocument();
    });

    const tokensTab = screen.getByRole('tab', { name: '02. Tokens' });
    fireEvent.mouseDown(tokensTab);
    fireEvent.click(tokensTab);

    expect(screen.getByText('7 Tokens')).toBeInTheDocument();
  });
});
