import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import { RouteBadge } from './RouteBadge';
import { ToolCallItem } from './ToolCallItem';
import type { AgentRun } from '@/services/agentTypes';

export interface RunTraceProps {
  run: AgentRun | null;
  className?: string;
}

/** Panel de resumen de la última ejecución del asistente (DESIGN.md 5.3 y 6.5). */
export function RunTrace({ run, className }: RunTraceProps) {
  return (
    <Card className={className}>
      <CardHeader className="p-4 pb-3">
        <CardTitle className="text-base font-semibold">Última ejecución</CardTitle>
      </CardHeader>
      <CardContent className="p-4 pt-0 space-y-3 text-sm">
        {!run ? (
          <p className="text-xs text-text-secondary">
            Envía un mensaje para inspeccionar la ruta, modelo y herramientas ejecutadas.
          </p>
        ) : (
          <>
            <dl className="space-y-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <dt className="text-text-secondary">Ruta</dt>
                <dd>
                  <RouteBadge route={run.route} />
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-text-secondary">Modelo</dt>
                <dd className="font-mono text-foreground">{run.model}</dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-text-secondary">Latencia</dt>
                <dd className="font-mono text-foreground">{run.latency_ms.toFixed(1)} ms</dd>
              </div>
            </dl>

            <Separator />

            <div className="space-y-2">
              <h4 className="text-xs font-medium text-text-secondary">Herramientas</h4>
              {run.tool_calls.length === 0 ? (
                <p className="text-xs text-text-muted">Sin herramientas ejecutadas.</p>
              ) : (
                <div className="space-y-2">
                  {run.tool_calls.map((toolCall, idx) => (
                    <ToolCallItem key={`${toolCall.name}-${idx}`} toolCall={toolCall} />
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
