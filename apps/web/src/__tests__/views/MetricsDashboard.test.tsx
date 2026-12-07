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
});
