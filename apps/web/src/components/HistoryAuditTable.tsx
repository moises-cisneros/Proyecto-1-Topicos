import React, { useEffect, useState } from 'react';
import { HistoryResponse, MessageAuditRecord, getHistory } from '../services/api';
import { AlertTriangle, ChevronLeft, ChevronRight, Clock, Eye, RefreshCw } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Skeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/EmptyState';
import { TokenChip } from '@/components/ui/TokenChip';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

interface HistoryAuditTableProps {
  onSelectMessage?: (text: string) => void;
}

export const HistoryAuditTable: React.FC<HistoryAuditTableProps> = ({ onSelectMessage }) => {
  const [historyData, setHistoryData] = useState<HistoryResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [limit, setLimit] = useState<number>(10);
  const [page, setPage] = useState<number>(() => {
    const saved = localStorage.getItem('sms_sentinel_history_page');
    const parsed = saved ? parseInt(saved, 10) : 0;
    return isNaN(parsed) || parsed < 0 ? 0 : parsed;
  });

  useEffect(() => {
    localStorage.setItem('sms_sentinel_history_page', page.toString());
  }, [page]);

  const loadHistory = async (pageIndex: number, pageLimit: number = limit) => {
    setLoading(true);
    setError(null);
    try {
      const data = await getHistory(pageLimit, pageIndex * pageLimit);
      setHistoryData(data);
    } catch {
      setError('No se pudo sincronizar el registro de actividad desde el servidor.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory(page, limit);
  }, [page, limit]);

  const totalRecords = historyData?.total || 0;
  const totalPages = Math.ceil(totalRecords / limit) || 1;

  const formatDate = (isoStr: string) => {
    try {
      const date = new Date(isoStr);
      return date.toLocaleString('es-ES', {
        dateStyle: 'short',
        timeStyle: 'medium',
      });
    } catch {
      return isoStr;
    }
  };

  return (
    <div className="space-y-4">
      <div className="border-b border-border pb-2 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-xl font-semibold text-foreground">
              Registro de Actividad y Amenazas
            </h2>
            <Badge variant="info">
              <Clock className="w-3.5 h-3.5" aria-hidden="true" />
              Tiempo Real
            </Badge>
          </div>
          <p className="text-xs text-text-secondary mt-1">
            Trazabilidad inmutable de clasificaciones realizadas, niveles de riesgo y tiempos de
            respuesta.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="historyLimit" className="text-xs font-mono text-text-secondary">
            Registros:
          </label>
          <select
            id="historyLimit"
            value={limit}
            onChange={(e) => {
              setLimit(Number(e.target.value));
              setPage(0);
            }}
            className="h-8 rounded-md border border-input bg-subtle px-2 text-xs font-mono text-foreground"
          >
            <option value={10}>10</option>
            <option value={20}>20</option>
            <option value={50}>50</option>
          </select>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => loadHistory(page, limit)}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Refrescar Historial
          </Button>
        </div>
      </div>

      <Card className="overflow-hidden">
        {loading ? (
          <div
            className="p-6 space-y-3"
            aria-busy="true"
            aria-label="Cargando historial de eventos"
          >
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        ) : error ? (
          <Alert
            variant="threat"
            className="rounded-none border-0 border-b border-threat-border items-center justify-between font-mono text-xs"
          >
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <AlertDescription>{error}</AlertDescription>
            </div>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => loadHistory(page, limit)}
            >
              Reintentar
            </Button>
          </Alert>
        ) : historyData && historyData.records.length > 0 ? (
          <TooltipProvider>
            <Table className="font-mono text-xs">
              <TableHeader>
                <TableRow>
                  <TableHead className="w-12">ID</TableHead>
                  <TableHead className="w-36">Fecha / Hora</TableHead>
                  <TableHead>Texto del Mensaje</TableHead>
                  <TableHead className="w-32">Predicción</TableHead>
                  <TableHead className="w-28">Prob. Spam</TableHead>
                  <TableHead className="w-36">Vectores</TableHead>
                  <TableHead className="w-24">Latencia</TableHead>
                  <TableHead className="w-20 text-center">Acción</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {historyData.records.map((rec: MessageAuditRecord) => {
                  const isSpam = rec.prediction.toLowerCase() === 'spam';
                  return (
                    <TableRow key={rec.id} className="text-text-secondary">
                      <TableCell className="font-bold text-foreground">#{rec.id}</TableCell>
                      <TableCell className="text-[11px] text-muted-foreground">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="w-3 h-3" aria-hidden="true" />
                          {formatDate(rec.created_at)}
                        </span>
                      </TableCell>
                      <TableCell className="max-w-md font-sans">
                        <Tooltip>
                          <TooltipTrigger asChild>
                            <span className="block truncate cursor-default">
                              {rec.message_text}
                            </span>
                          </TooltipTrigger>
                          <TooltipContent className="max-w-sm break-words">
                            {rec.message_text}
                          </TooltipContent>
                        </Tooltip>
                      </TableCell>
                      <TableCell>
                        <Badge variant={isSpam ? 'threat' : 'safe'}>
                          {isSpam ? 'SPAM / FRAUDE' : 'LEGÍTIMO'}
                        </Badge>
                      </TableCell>
                      <TableCell
                        className={`font-bold ${
                          isSpam ? 'text-threat-text' : 'text-text-secondary'
                        }`}
                      >
                        {(rec.probability_spam * 100).toFixed(1)}%
                      </TableCell>
                      <TableCell>
                        <div className="flex flex-wrap gap-1">
                          {rec.detected_tokens && rec.detected_tokens.length > 0 ? (
                            rec.detected_tokens.map((tok, i) => (
                              <TokenChip key={`${tok}-${i}`} token={tok} />
                            ))
                          ) : (
                            <span className="text-[10px] text-muted-foreground">-</span>
                          )}
                        </div>
                      </TableCell>
                      <TableCell className="text-[11px] text-primary font-bold">
                        {rec.latency_ms} ms
                      </TableCell>
                      <TableCell className="text-center">
                        {onSelectMessage && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => onSelectMessage(rec.message_text)}
                            title="Inspeccionar en el analizador"
                            aria-label="Inspeccionar en el analizador"
                            icon={<Eye className="w-3.5 h-3.5" />}
                          />
                        )}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </TooltipProvider>
        ) : (
          <div className="p-6">
            <EmptyState
              icon={<Clock />}
              message="No se han registrado auditorías de inferencia aún. Clasifique mensajes en el analizador para comenzar el registro."
            />
          </div>
        )}

        {/* Paginación */}
        {totalRecords > limit && (
          <div className="p-3 border-t border-border bg-subtle flex items-center justify-between text-xs font-mono">
            <span className="text-text-secondary">
              Mostrando {page * limit + 1} - {Math.min((page + 1) * limit, totalRecords)} de{' '}
              {totalRecords} auditorías
            </span>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={page === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                icon={<ChevronLeft className="w-3.5 h-3.5" />}
              >
                Anterior
              </Button>
              <span className="text-foreground font-bold">
                Pág. {page + 1} de {totalPages}
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={page + 1 >= totalPages}
                onClick={() => setPage((p) => p + 1)}
              >
                Siguiente
                <ChevronRight className="w-3.5 h-3.5" />
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
};
