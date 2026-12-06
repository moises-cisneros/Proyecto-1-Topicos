import { useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible';
import type { ToolCall } from '@/services/agentTypes';

export interface ToolCallItemProps {
  toolCall: ToolCall;
}

/** Elemento plegable de una invocación de herramienta en la traza (DESIGN.md 5.3). */
export function ToolCallItem({ toolCall }: ToolCallItemProps) {
  const [open, setOpen] = useState(false);

  return (
    <Collapsible open={open} onOpenChange={setOpen} className="rounded-md border border-border bg-subtle">
      <CollapsibleTrigger asChild>
        <button
          type="button"
          className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs hover:bg-accent focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        >
          <span className="flex items-center gap-1.5 font-mono font-medium text-foreground">
            {open ? (
              <ChevronDown className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
            ) : (
              <ChevronRight className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
            )}
            {toolCall.name}
          </span>
          <span className="flex items-center gap-2">
            <Badge variant={toolCall.status === 'ok' ? 'safe' : 'neutral'}>
              {toolCall.status}
            </Badge>
            <span className="font-mono text-text-muted">
              {toolCall.latency_ms.toFixed(1)} ms
            </span>
          </span>
        </button>
      </CollapsibleTrigger>
      <CollapsibleContent className="border-t border-border px-3 py-2 space-y-2 text-xs font-mono">
        <div>
          <p className="text-text-secondary mb-1">Argumentos</p>
          <pre className="overflow-x-auto whitespace-pre-wrap break-words text-foreground">
            {JSON.stringify(toolCall.arguments, null, 2)}
          </pre>
        </div>
        {toolCall.result && (
          <div>
            <p className="text-text-secondary mb-1">Resultado</p>
            <pre className="overflow-x-auto whitespace-pre-wrap break-words text-foreground">
              {JSON.stringify(toolCall.result, null, 2)}
            </pre>
          </div>
        )}
      </CollapsibleContent>
    </Collapsible>
  );
}
