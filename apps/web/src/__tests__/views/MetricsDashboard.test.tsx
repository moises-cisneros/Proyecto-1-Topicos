import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MetricsDashboard } from '@/components/MetricsDashboard';
import * as api from '@/services/api';

vi.mock('@/services/api', async () => {
  const actual = await vi.importActual<typeof import('@/services/api')>('@/services/api');
  return {
    ...actual,
    getMetrics: vi.fn(),
  };
});

const MOCK_METRICS: api.MetricsResponse = {
  timestamp: '2026-12-06T00:00:00Z',
  winner_model: 'LogisticRegression',
  hyperparameter_tuning: {},
  benchmark_summary: [
    {
      model_name: 'DummyClassifier (Baseline)',
      confusion_matrix: {
        tn: 965,
        fp: 0,
        fn: 150,
        tp: 0,
        matrix: [
          [965, 0],
          [150, 0],
        ],
      },
      rates: { false_positive_rate: 0, false_negative_rate: 1 },
      class_metrics: {
        ham: { precision: 0.865, recall: 1.0, f1_score: 0.928, support: 965 },
        spam: { precision: 0.0, recall: 0.0, f1_score: 0.0, support: 150 },
      },
      aggregate_metrics: { accuracy: 0.865, f1_macro: 0.464, f1_weighted: 0.803 },
      training_duration_seconds: 0.1,
    },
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
};

describe('MetricsDashboard', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it('muestra Skeleton en estado cargando y luego las métricas y matriz de confusión', async () => {
    vi.mocked(api.getMetrics).mockResolvedValueOnce(MOCK_METRICS);

    render(<MetricsDashboard />);

    expect(screen.getByLabelText('Cargando métricas y benchmarks de modelos')).toHaveAttribute(
      'aria-busy',
      'true',
    );

    await waitFor(() => {
      expect(screen.getByText('Panel de Evaluación y Rendimiento ML')).toBeInTheDocument();
    });

    expect(screen.getByTestId('cell-tn')).toHaveTextContent('958');
    expect(screen.getByTestId('cell-fp')).toHaveTextContent('7');
    expect(screen.getByTestId('cell-fn')).toHaveTextContent('12');
    expect(screen.getByTestId('cell-tp')).toHaveTextContent('138');
    expect(
      screen.getByText('Tabla Comparativa de Benchmarking (Línea Base vs Candidatos)'),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'DummyClassifier' }));
    expect(screen.getByTestId('cell-tn')).toHaveTextContent('965');
  });

  it('muestra estado de error y permite reintentar', async () => {
    vi.mocked(api.getMetrics)
      .mockRejectedValueOnce(new Error('Error 500'))
      .mockResolvedValueOnce(MOCK_METRICS);

    render(<MetricsDashboard />);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(
        'No se pudieron recuperar las métricas desde /metrics.',
      );
    });

    fireEvent.click(screen.getByRole('button', { name: 'Reintentar' }));

    await waitFor(() => {
      expect(screen.getByText('Panel de Evaluación y Rendimiento ML')).toBeInTheDocument();
    });
  });

  it('selecciona automáticamente winner_model cuando localStorage está vacío aunque no esté en índice 1', async () => {
    const metricsWithWinnerAtIndex2: api.MetricsResponse = {
      ...MOCK_METRICS,
      winner_model: 'MultinomialNB',
      benchmark_summary: [
        MOCK_METRICS.benchmark_summary[0],
        {
          ...MOCK_METRICS.benchmark_summary[1],
          model_name: 'LogisticRegression',
          confusion_matrix: {
            tn: 100,
            fp: 1,
            fn: 2,
            tp: 10,
            matrix: [
              [100, 1],
              [2, 10],
            ],
          },
        },
        {
          ...MOCK_METRICS.benchmark_summary[1],
          model_name: 'MultinomialNB (Challenger)',
          confusion_matrix: {
            tn: 777,
            fp: 3,
            fn: 4,
            tp: 88,
            matrix: [
              [777, 3],
              [4, 88],
            ],
          },
        },
      ],
    };
    vi.mocked(api.getMetrics).mockResolvedValueOnce(metricsWithWinnerAtIndex2);

    render(<MetricsDashboard />);

    await waitFor(() => {
      expect(screen.getByTestId('cell-tn')).toHaveTextContent('777');
    });
    expect(screen.getByTestId('cell-tp')).toHaveTextContent('88');
  });

  it('prefiere la coincidencia exacta de winner_model sobre una que solo lo contiene', async () => {
    const metricsWithContainingEntryFirst: api.MetricsResponse = {
      ...MOCK_METRICS,
      winner_model: 'LogisticRegression',
      benchmark_summary: [
        {
          ...MOCK_METRICS.benchmark_summary[1],
          model_name: 'LogisticRegression (baseline variant)',
          confusion_matrix: {
            tn: 111,
            fp: 1,
            fn: 1,
            tp: 11,
            matrix: [
              [111, 1],
              [1, 11],
            ],
          },
        },
        {
          ...MOCK_METRICS.benchmark_summary[1],
          model_name: 'LogisticRegression',
          confusion_matrix: {
            tn: 555,
            fp: 5,
            fn: 6,
            tp: 66,
            matrix: [
              [555, 5],
              [6, 66],
            ],
          },
        },
      ],
    };
    vi.mocked(api.getMetrics).mockResolvedValueOnce(metricsWithContainingEntryFirst);

    render(<MetricsDashboard />);

    await waitFor(() => {
      expect(screen.getByTestId('cell-tn')).toHaveTextContent('555');
    });
    expect(screen.getByTestId('cell-tp')).toHaveTextContent('66');
  });

  it('respeta la selección guardada en localStorage cuando existe', async () => {
    localStorage.setItem('sms_sentinel_metrics_model_idx', '0');
    vi.mocked(api.getMetrics).mockResolvedValueOnce(MOCK_METRICS);

    render(<MetricsDashboard />);

    await waitFor(() => {
      expect(screen.getByTestId('cell-tn')).toHaveTextContent('965');
    });
  });

  it.each(['abc', '-1', '99'])(
    'descarta una selección guardada inválida (%s) y selecciona winner_model',
    async (saved) => {
      localStorage.setItem('sms_sentinel_metrics_model_idx', saved);
      vi.mocked(api.getMetrics).mockResolvedValueOnce(MOCK_METRICS);

      render(<MetricsDashboard />);

      await waitFor(() => {
        expect(screen.getByTestId('cell-tn')).toHaveTextContent('958');
      });
      expect(localStorage.getItem('sms_sentinel_metrics_model_idx')).toBeNull();
    },
  );

  it('no guarda la selección automática, así un reentrenamiento vuelve a elegir al ganador', async () => {
    vi.mocked(api.getMetrics).mockResolvedValueOnce(MOCK_METRICS);
    const { unmount } = render(<MetricsDashboard />);
    await waitFor(() => {
      expect(screen.getByTestId('cell-tn')).toHaveTextContent('958');
    });
    expect(localStorage.getItem('sms_sentinel_metrics_model_idx')).toBeNull();
    unmount();

    vi.mocked(api.getMetrics).mockResolvedValueOnce({
      ...MOCK_METRICS,
      winner_model: MOCK_METRICS.benchmark_summary[0].model_name,
    });
    render(<MetricsDashboard />);
    await waitFor(() => {
      expect(screen.getByTestId('cell-tn')).toHaveTextContent('965');
    });
  });

  it('guarda la selección cuando el usuario elige un modelo', async () => {
    vi.mocked(api.getMetrics).mockResolvedValueOnce(MOCK_METRICS);
    render(<MetricsDashboard />);
    await waitFor(() => {
      expect(screen.getByTestId('cell-tn')).toHaveTextContent('958');
    });

    fireEvent.click(screen.getByRole('button', { name: 'DummyClassifier' }));

    await waitFor(() => {
      expect(screen.getByTestId('cell-tn')).toHaveTextContent('965');
    });
    expect(localStorage.getItem('sms_sentinel_metrics_model_idx')).toBe('0');
  });
});
