import React, { useEffect, useState } from 'react';
import { MetricsResponse, ModelBenchmarkItem, getMetrics } from '../services/api';
import { AlertTriangle, BarChart3 } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Skeleton } from '@/components/ui/skeleton';
import { MetricTile } from '@/components/ui/MetricTile';
import { ConfusionMatrix } from '@/components/ui/ConfusionMatrix';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';

const MODEL_IDX_KEY = 'sms_sentinel_metrics_model_idx';

/** Returns the saved model index when it is a non-negative integer below `count`, else null. */
const readSavedModelIdx = (count?: number): number | null => {
  const saved = localStorage.getItem(MODEL_IDX_KEY);
  if (saved === null || !/^\d+$/.test(saved)) return null;
  const parsed = Number(saved);
  return count !== undefined && parsed >= count ? null : parsed;
};

export const MetricsDashboard: React.FC = () => {
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedModelIdx, setSelectedModelIdx] = useState<number | null>(() =>
    readSavedModelIdx(),
  );

  // Only an explicit user choice is persisted. The auto-selected winner is not saved, so the
  // dashboard picks the winner again after a retrain changes it.
  const selectModel = (idx: number) => {
    setSelectedModelIdx(idx);
    localStorage.setItem(MODEL_IDX_KEY, idx.toString());
  };

  const loadMetricsData = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getMetrics();
      setMetrics(data);
      // Auto select the winner model unless the user saved a valid choice; an invalid or
      // out-of-range saved value is discarded.
      if (readSavedModelIdx(data.benchmark_summary.length) === null) {
        localStorage.removeItem(MODEL_IDX_KEY);
        const winnerName = data.winner_model?.toLowerCase();
        const names = data.benchmark_summary.map((m) => m.model_name.toLowerCase());
        // Exact match first; a name that only contains the winner is the fallback.
        let winnerIdx = winnerName ? names.indexOf(winnerName) : -1;
        if (winnerName && winnerIdx === -1) {
          winnerIdx = names.findIndex((name) => name.includes(winnerName));
        }
        setSelectedModelIdx(winnerIdx !== -1 ? winnerIdx : 0);
      }
    } catch {
      setError('No se pudieron recuperar las métricas desde /metrics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMetricsData();
  }, []);

  if (loading) {
    return (
      <div
        className="space-y-6"
        aria-busy="true"
        aria-label="Cargando métricas y benchmarks de modelos"
      >
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-24 w-full" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <Skeleton className="lg:col-span-6 h-56 w-full" />
          <Skeleton className="lg:col-span-6 h-56 w-full" />
        </div>
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (error || !metrics) {
    return (
      <Alert variant="threat" className="items-center justify-between font-mono text-xs">
        <div className="flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <AlertDescription>{error || 'Error al cargar métricas'}</AlertDescription>
        </div>
        <Button type="button" variant="secondary" size="sm" onClick={loadMetricsData}>
          Reintentar
        </Button>
      </Alert>
    );
  }

  const effectiveIdx = selectedModelIdx ?? 0;
  const selectedModel: ModelBenchmarkItem =
    metrics.benchmark_summary[effectiveIdx] || metrics.benchmark_summary[0];
  const { confusion_matrix } = selectedModel;

  return (
    <div className="space-y-6">
      <div className="border-b border-border pb-2 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-xl font-semibold text-foreground">
              Panel de Evaluación y Rendimiento ML
            </h2>
          </div>
          <p className="text-xs text-text-secondary mt-1">
            Evaluación sobre conjunto holdout independiente (1.115 SMS) con 5-Fold Stratified
            Cross-Validation.
          </p>
        </div>

        {/* Selector de Modelo para Matriz */}
        <div className="flex flex-wrap items-center gap-2">
          {metrics.benchmark_summary.map((m, idx) => (
            <Button
              key={idx}
              type="button"
              variant={effectiveIdx === idx ? 'primary' : 'secondary'}
              size="sm"
              onClick={() => selectModel(idx)}
              className="font-mono text-xs"
            >
              {m.model_name.replace(' (Challenger)', '').replace(' (Baseline)', '')}
            </Button>
          ))}
        </div>
      </div>

      {/* Fila de MetricTile */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
        <MetricTile
          label="Exactitud"
          value={`${(selectedModel.aggregate_metrics.accuracy * 100).toFixed(2)}%`}
          note="Accuracy"
        />
        <MetricTile
          label="Precisión (Spam)"
          value={`${(selectedModel.class_metrics.spam.precision * 100).toFixed(2)}%`}
          note={`Support ${selectedModel.class_metrics.spam.support}`}
        />
        <MetricTile
          label="Exhaustividad (Spam)"
          value={`${(selectedModel.class_metrics.spam.recall * 100).toFixed(2)}%`}
          note={`Tasa FN ${(selectedModel.rates.false_negative_rate * 100).toFixed(2)}%`}
        />
        <MetricTile
          label="F1-Macro"
          value={`${(selectedModel.aggregate_metrics.f1_macro * 100).toFixed(2)}%`}
          note={`F1 Spam ${(selectedModel.class_metrics.spam.f1_score * 100).toFixed(2)}%`}
        />
        <MetricTile
          label="Tiempo Entrenamiento"
          value={`${selectedModel.training_duration_seconds}s`}
          note={`Tasa FP ${(selectedModel.rates.false_positive_rate * 100).toFixed(2)}%`}
        />
      </div>

      {/* Grid: Matriz de Confusión y Métricas Agregadas */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Matriz de Confusión 2x2 */}
        <div className="lg:col-span-6 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-foreground font-mono flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-primary" />
              Matriz de Confusión: {selectedModel.model_name}
            </h3>
            <span className="text-xs font-mono text-muted-foreground">Test N = 1,115</span>
          </div>
          <ConfusionMatrix
            tn={confusion_matrix.tn}
            fp={confusion_matrix.fp}
            fn={confusion_matrix.fn}
            tp={confusion_matrix.tp}
          />
        </div>

        {/* Desglose de Métricas del Modelo Seleccionado */}
        <Card className="lg:col-span-6 p-5 space-y-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-border pb-2 mb-3">
              <h3 className="text-sm font-semibold text-foreground font-mono">
                Métricas por Clase (Holdout 20%)
              </h3>
              <span className="text-xs font-mono text-primary font-bold">
                F1-Macro: {(selectedModel.aggregate_metrics.f1_macro * 100).toFixed(2)}%
              </span>
            </div>

            <div className="space-y-3">
              {/* Ham */}
              <Card variant="subtle" className="p-3 font-mono text-xs space-y-1">
                <div className="flex justify-between font-bold text-safe-text">
                  <span>
                    Clase HAM (Legítimos - Support {selectedModel.class_metrics.ham.support})
                  </span>
                  <span>F1: {(selectedModel.class_metrics.ham.f1_score * 100).toFixed(2)}%</span>
                </div>
                <div className="flex justify-between text-[11px] text-text-secondary">
                  <span>
                    Precisión: {(selectedModel.class_metrics.ham.precision * 100).toFixed(2)}%
                  </span>
                  <span>Recall: {(selectedModel.class_metrics.ham.recall * 100).toFixed(2)}%</span>
                </div>
              </Card>

              {/* Spam */}
              <Card variant="subtle" className="p-3 font-mono text-xs space-y-1">
                <div className="flex justify-between font-bold text-threat-text">
                  <span>
                    Clase SPAM (Phishing - Support {selectedModel.class_metrics.spam.support})
                  </span>
                  <span>F1: {(selectedModel.class_metrics.spam.f1_score * 100).toFixed(2)}%</span>
                </div>
                <div className="flex justify-between text-[11px] text-text-secondary">
                  <span>
                    Precisión: {(selectedModel.class_metrics.spam.precision * 100).toFixed(2)}%
                  </span>
                  <span>Recall: {(selectedModel.class_metrics.spam.recall * 100).toFixed(2)}%</span>
                </div>
              </Card>
            </div>
          </div>

          <div className="border-t border-border pt-3 mt-4 text-xs font-mono text-muted-foreground flex justify-between">
            <span>
              Exactitud (Accuracy): {(selectedModel.aggregate_metrics.accuracy * 100).toFixed(2)}%
            </span>
            <span>Tiempo Entrenamiento: {selectedModel.training_duration_seconds}s</span>
          </div>
        </Card>
      </div>

      {/* Tabla Comparativa de Todos los Modelos Evaluados */}
      <Card className="overflow-hidden">
        <div className="p-4 border-b border-border bg-subtle">
          <h3 className="text-sm font-semibold text-foreground font-mono">
            Tabla Comparativa de Benchmarking (Línea Base vs Candidatos)
          </h3>
        </div>
        <Table className="font-mono text-xs">
          <TableHeader>
            <TableRow>
              <TableHead>Modelo</TableHead>
              <TableHead>Accuracy</TableHead>
              <TableHead>F1 Spam</TableHead>
              <TableHead>Recall Spam</TableHead>
              <TableHead>Falsos Positivos</TableHead>
              <TableHead>F1 Macro</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {metrics.benchmark_summary.map((m, idx) => {
              const isSelected = selectedModelIdx === idx;
              return (
                <TableRow
                  key={idx}
                  onClick={() => selectModel(idx)}
                  className={`cursor-pointer ${
                    isSelected ? 'bg-accent font-bold text-foreground' : 'text-text-secondary'
                  }`}
                >
                  <TableCell className="flex items-center gap-2">
                    {m.model_name.includes('Logistic') && (
                      <span className="w-2 h-2 rounded-full bg-primary" />
                    )}
                    {m.model_name}
                  </TableCell>
                  <TableCell>{(m.aggregate_metrics.accuracy * 100).toFixed(2)}%</TableCell>
                  <TableCell className="text-threat-text font-bold">
                    {(m.class_metrics.spam.f1_score * 100).toFixed(2)}%
                  </TableCell>
                  <TableCell>{(m.class_metrics.spam.recall * 100).toFixed(2)}%</TableCell>
                  <TableCell>{m.confusion_matrix.fp}</TableCell>
                  <TableCell className="text-primary font-bold">
                    {(m.aggregate_metrics.f1_macro * 100).toFixed(2)}%
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
};
