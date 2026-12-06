import * as React from 'react';
import { Send } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import { AGENT_MAX_CHARS } from '@/services/agentTypes';

export interface ChatComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  disabled?: boolean;
  inputRef?: React.RefObject<HTMLTextAreaElement>;
}

/** Compositor de mensajes con contador n / 1000 y atajo Enter / Mayús+Enter (DESIGN.md 5.3 y 6.5). */
export function ChatComposer({
  value,
  onChange,
  onSend,
  disabled = false,
  inputRef,
}: ChatComposerProps) {
  const length = value.length;
  const isOverLimit = length > AGENT_MAX_CHARS;
  const isEmpty = value.trim().length === 0;
  const canSend = !disabled && !isOverLimit && !isEmpty;

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      if (canSend) {
        onSend();
      }
    }
  };

  return (
    <div className="space-y-2">
      <div className="relative">
        <Textarea
          ref={inputRef}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          disabled={disabled}
          invalid={isOverLimit}
          rows={3}
          placeholder="Escribe un mensaje o pega un SMS para analizar…"
          aria-label="Mensaje para el asistente"
        />
      </div>
      <div className="flex items-center justify-between gap-3">
        <span
          data-testid="composer-counter"
          className={cn(
            'font-mono text-xs',
            isOverLimit ? 'text-threat-text font-medium' : 'text-text-muted',
          )}
        >
          {length} / {AGENT_MAX_CHARS}
        </span>
        <Button
          type="button"
          variant="primary"
          size="md"
          disabled={!canSend}
          onClick={onSend}
          icon={<Send className="h-4 w-4" />}
        >
          Enviar
        </Button>
      </div>
    </div>
  );
}
