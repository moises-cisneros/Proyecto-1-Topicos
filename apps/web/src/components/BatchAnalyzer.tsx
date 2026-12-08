import React, { useEffect, useState } from 'react';
import { BatchResponse, predictBatchCsv, PredictionResponse } from '../services/api';
import sampleCsvContent from '@resources/example/batch_samples.csv?raw';
import {
  AlertTriangle,
  ArrowRight,
  Download,
  Filter,
  RefreshCw,
  Search,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { FileDropzone } from '@/components/ui/FileDropzone';
import { MetricTile } from '@/components/ui/MetricTile';
import { RiskBadge } from '@/components/ui/RiskBadge';
import { TokenChip } from '@/components/ui/TokenChip';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';

interface BatchAnalyzerProps {
  onInspectMessage?: (text: string) => void;
}

export const BatchAnalyzer: React.FC<BatchAnalyzerProps> = ({ onInspectMessage }) => {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [batchResult, setBatchResult] = useState<BatchResponse | null>(() => {
    try {
      const saved = sessionStorage.getItem('sms_sentinel_batch_result');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [searchTerm, setSearchTerm] = useState<string>(() => {
    return sessionStorage.getItem('sms_sentinel_batch_search') || '';
  });
  const [filterType, setFilterType] = useState<'all' | 'spam' | 'ham' | 'critical'>(() => {
    const saved = localStorage.getItem('sms_sentinel_batch_filter');
    if (saved === 'all' || saved === 'spam' || saved === 'ham' || saved === 'critical') {
      return saved;
    }
    return 'all';
  });
  const [currentPage, setCurrentPage] = useState<number>(() => {
    const saved = sessionStorage.getItem('sms_sentinel_batch_page');
    const parsed = saved ? parseInt(saved, 10) : 1;
    return isNaN(parsed) || parsed < 1 ? 1 : parsed;
  });

  useEffect(() => {
    if (batchResult) {
      try {
        sessionStorage.setItem('sms_sentinel_batch_result', JSON.stringify(batchResult));
      } catch {
        // Ignore quota limits
      }
    } else {
      sessionStorage.removeItem('sms_sentinel_batch_result');
    }
  }, [batchResult]);

  useEffect(() => {
    localStorage.setItem('sms_sentinel_batch_filter', filterType);
  }, [filterType]);

  useEffect(() => {
    sessionStorage.setItem('sms_sentinel_batch_search', searchTerm);
  }, [searchTerm]);

  useEffect(() => {
    sessionStorage.setItem('sms_sentinel_batch_page', currentPage.toString());
  }, [currentPage]);
  const pageSize = 10;

  const handleFileSelect = (selected: File) => {
    if (!selected.name.endsWith('.csv')) {
      setError('El archivo seleccionado debe tener extensión .csv');
      setFile(null);
      return;
    }
    setFile(selected);
    setError(null);
  };

  const handleLoadSampleCSV = () => {
    const blob = new Blob([sampleCsvContent], { type: 'text/csv' });
    const sampleFile = new File([blob], 'sms_amenazas_muestra.csv', { type: 'text/csv' });
    setFile(sampleFile);
    setError(null);
  };

  const handleProcessBatch = async () => {
    if (!file) {
      setError('Por favor seleccione o arrastre un archivo .csv para procesar.');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const result = await predictBatchCsv(file);
      setBatchResult(result);
      setCurrentPage(1);
    } catch (err: unknown) {
      if (typeof err === 'object' && err !== null && 'response' in err) {
        const axErr = err as {
          response?: {
            status?: number;
            data?: {
              detail?:
                | string
                | Array<{ msg?: string; loc?: (string | number)[] }>
                | Record<string, unknown>;
            };
          };
          message?: string;
        };
        const status = axErr.response?.status;
        const detail = axErr.response?.data?.detail;

        if (typeof detail === 'string') {
          setError(detail);
        } else if (Array.isArray(detail) && detail.length > 0) {
          const messages = detail
            .map((item) => {
              if (typeof item === 'object' && item !== null && 'msg' in item) {
                return item.msg;
              }
              return String(item);
            })
            .filter(Boolean)
            .join(' | ');
          setError(messages || 'Formato o estructura inválida en el archivo CSV.');
        } else if (status === 404) {
          setError('El servicio de procesamiento por lotes no fue encontrado (HTTP 404).');
        } else if (status === 503) {
          setError('El modelo de detección no se encuentra disponible en este momento (HTTP 503).');
        } else if (status && status >= 500) {
          setError('Error interno en el servidor durante el procesamiento del archivo CSV.');
        } else {
          setError(axErr.message || 'Formato o estructura inválida en el archivo CSV.');
        }
      } else if (typeof err === 'object' && err !== null && 'message' in err) {
        const standardErr = err as { message: string };
        setError(standardErr.message || 'No fue posible conectar con el servidor.');
      } else {
        setError(
          'El servicio de procesamiento masivo no está disponible temporalmente. Intente nuevamente.',
        );
      }
    } finally {
      setLoading(false);
    }
  };

  const handleExportCSV = () => {
    if (!batchResult) return;
    const headers = [
      'id',
      'texto',
      'clasificacion',
      'probabilidad_spam',
      'probabilidad_ham',
      'nivel_riesgo',
      'tokens_detectados',
      'latencia_ms',
    ];
    const rows = batchResult.predictions.map((p, idx) => [
      idx + 1,
      `"${(p.text || '').replace(/"/g, '""')}"`,
      p.label,
      p.spam_probability,
      p.ham_probability,
      p.risk_level,
      `"${p.detected_tokens.join(';')}"`,
      p.latency_ms,
    ]);
    const csvContent = [headers.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `auditoria_sms_lote_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const handleExportJSON = () => {
    if (!batchResult) return;
    const blob = new Blob([JSON.stringify(batchResult, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `auditoria_sms_lote_${Date.now()}.json`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Filtrado de predicciones
  const filteredPredictions = (batchResult?.predictions || []).filter(
    (item: PredictionResponse) => {
      const textMatch =
        (item.text || '').toLowerCase().includes(searchTerm.toLowerCase()) ||
        item.detected_tokens.some((t) => t.toLowerCase().includes(searchTerm.toLowerCase()));

      if (!textMatch) return false;

      if (filterType === 'spam') return item.label === 'spam';
      if (filterType === 'ham') return item.label === 'ham';
      if (filterType === 'critical') return item.risk_level === 'CRÍTICO';
      return true;
    },
  );

  const totalPages = Math.ceil(filteredPredictions.length / pageSize) || 1;
  const paginatedPredictions = filteredPredictions.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize,
  );

  return (
    <div className="space-y-6">
      {/* Zona de Carga de Archivos */}
      <Card className="p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
          <div>
            <h3 className="text-base font-bold text-foreground flex items-center gap-2">
              <UploadCloud className="w-5 h-5 text-primary" />
              Ingesta Masiva de Datasets y Archivos CSV
            </h3>
            <p className="text-xs text-text-secondary mt-0.5">
              Procesamiento paralelo de lotes de mensajes con auditoría inmutable en PostgreSQL.
            </p>
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={handleLoadSampleCSV}
            icon={<Sparkles className="w-3.5 h-3.5 text-primary" />}
          >
            Cargar Lote de Muestra (10 SMS)
          </Button>
        </div>

        {/* Dropzone */}
        <FileDropzone
          onFileSelect={handleFileSelect}
          file={file}
          error={error}
          showErrorMessage={false}
          accept=".csv"
          label="Archivo CSV"
        />
        <p className="text-xs text-text-secondary text-center">
          Admite columnas: <code className="text-primary">text</code>,{' '}
          <code className="text-primary">text_es</code>,{' '}
          <code className="text-primary">mensaje</code> o <code className="text-primary">sms</code>{' '}
          (hasta 1.000 filas por lote)
        </p>

        {error && (
          <Alert variant="threat" className="py-2.5 text-xs font-mono">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        <div className="flex items-center justify-end gap-3 pt-2">
          {file && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => {
                setFile(null);
                setBatchResult(null);
                setError(null);
              }}
            >
              Cancelar
            </Button>
          )}
          <Button
            type="button"
            variant="primary"
            size="md"
            disabled={!file || loading}
            onClick={handleProcessBatch}
            icon={loading ? <RefreshCw className="w-4 h-4" /> : <Sparkles className="w-4 h-4" />}
          >
            {loading ? 'Analizando Dataset por Lote...' : 'Ejecutar Clasificación de Lote'}
          </Button>
        </div>
      </Card>

      {/* Resumen Ejecutivo del Lote (KPIs) */}
      {batchResult && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <MetricTile
              label="Total Evaluados"
              value={String(batchResult.summary.total)}
              note="mensajes procesados"
            />
            <MetricTile
              label="Amenazas Phishing / Spam"
              value={`${batchResult.summary.spam_count} (${batchResult.summary.spam_percentage}%)`}
              note="vector malicioso"
              className="border-threat-border bg-threat-fill text-threat-text"
            />
            <MetricTile
              label="Comunicaciones Legítimas"
              value={String(batchResult.summary.ham_count)}
              note="mensajes benignos"
              className="border-safe-border bg-safe-fill text-safe-text"
            />
            <MetricTile
              label="Latencia Promedio"
              value={`${batchResult.summary.avg_latency_ms.toFixed(2)} ms`}
              note={`Total: ${batchResult.total_latency_ms.toFixed(1)} ms`}
            />
          </div>

          {/* Tabla de Resultados y Filtros */}
          <Card className="p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-border pb-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-mono text-text-secondary flex items-center gap-1">
                  <Filter className="w-3.5 h-3.5" />
                  Filtrar:
                </span>
                <Button
                  type="button"
                  variant={filterType === 'all' ? 'primary' : 'secondary'}
                  size="sm"
                  onClick={() => {
                    setFilterType('all');
                    setCurrentPage(1);
                  }}
                >
                  Todos ({batchResult.predictions.length})
                </Button>
                <Button
                  type="button"
                  variant={filterType === 'spam' ? 'danger' : 'secondary'}
                  size="sm"
                  onClick={() => {
                    setFilterType('spam');
                    setCurrentPage(1);
                  }}
                >
                  Spam ({batchResult.summary.spam_count})
                </Button>
                <Button
                  type="button"
                  variant={filterType === 'ham' ? 'primary' : 'secondary'}
                  size="sm"
                  onClick={() => {
                    setFilterType('ham');
                    setCurrentPage(1);
                  }}
                >
                  Ham ({batchResult.summary.ham_count})
                </Button>
                <Button
                  type="button"
                  variant={filterType === 'critical' ? 'danger' : 'secondary'}
                  size="sm"
                  onClick={() => {
                    setFilterType('critical');
                    setCurrentPage(1);
                  }}
                >
                  Riesgo Crítico
                </Button>
              </div>

              {/* Búsqueda y Exportación */}
              <div className="flex items-center gap-2">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 absolute left-2.5 top-3 text-muted-foreground" />
                  <Input
                    type="text"
                    value={searchTerm}
                    onChange={(e) => {
                      setSearchTerm(e.target.value);
                      setCurrentPage(1);
                    }}
                    placeholder="Buscar en el lote..."
                    aria-label="Buscar en el lote"
                    className="h-8 pl-8 text-xs"
                  />
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleExportCSV}
                  title="Descargar reporte en formato CSV"
                  icon={<Download className="w-3.5 h-3.5 text-primary" />}
                >
                  Descargar CSV
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleExportJSON}
                  title="Descargar reporte en formato JSON"
                  icon={<Download className="w-3.5 h-3.5 text-primary" />}
                >
                  Descargar JSON
                </Button>
              </div>
            </div>

            {/* Tabla */}
            <Table className="text-xs font-mono">
              <TableHeader>
                <TableRow>
                  <TableHead>#</TableHead>
                  <TableHead>Mensaje SMS</TableHead>
                  <TableHead className="text-center">Clasificación</TableHead>
                  <TableHead className="text-center">Riesgo</TableHead>
                  <TableHead className="text-right">P(Spam)</TableHead>
                  <TableHead>Tokens Detectados</TableHead>
                  <TableHead className="text-center">Acción</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {paginatedPredictions.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={7} className="py-6 text-center text-muted-foreground">
                      No se encontraron registros que coincidan con el filtro.
                    </TableCell>
                  </TableRow>
                ) : (
                  paginatedPredictions.map((row: PredictionResponse, idx: number) => {
                    const isSpam = row.label === 'spam';
                    return (
                      <TableRow key={idx}>
                        <TableCell className="text-muted-foreground">
                          {(currentPage - 1) * pageSize + idx + 1}
                        </TableCell>
                        <TableCell
                          className="font-sans max-w-md truncate text-foreground"
                          title={row.text}
                        >
                          {row.text || '(Texto procesado)'}
                        </TableCell>
                        <TableCell className="text-center">
                          <Badge variant={isSpam ? 'threat' : 'safe'}>
                            {row.label.toUpperCase()}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-center">
                          <RiskBadge level={row.risk_level} />
                        </TableCell>
                        <TableCell className="text-right font-mono">
                          {(row.spam_probability * 100).toFixed(1)}%
                        </TableCell>
                        <TableCell>
                          <div className="flex flex-wrap gap-1">
                            {row.detected_tokens.length > 0 ? (
                              row.detected_tokens.map((tok: string, tIdx: number) => (
                                <TokenChip key={`${tok}-${tIdx}`} token={tok} />
                              ))
                            ) : (
                              <span className="text-muted-foreground text-[10px]">—</span>
                            )}
                          </div>
                        </TableCell>
                        <TableCell className="text-center">
                          {onInspectMessage && row.text && (
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={() => onInspectMessage(row.text || '')}
                              title="Abrir en Visor Forense de NLP"
                            >
                              <span>Forense</span>
                              <ArrowRight className="w-3 h-3" />
                            </Button>
                          )}
                        </TableCell>
                      </TableRow>
                    );
                  })
                )}
              </TableBody>
            </Table>

            {/* Paginación */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between border-t border-border pt-3 text-xs font-mono">
                <span className="text-text-secondary">
                  Mostrando página {currentPage} de {totalPages} ({filteredPredictions.length}{' '}
                  registros)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={currentPage === 1}
                    onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                  >
                    Anterior
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={currentPage === totalPages}
                    onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                  >
                    Siguiente
                  </Button>
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
};
