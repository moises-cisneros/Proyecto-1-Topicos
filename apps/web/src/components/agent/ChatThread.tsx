import { useEffect, useRef } from 'react';
import { Loader2 } from 'lucide-react';
import { ScrollArea } from '@/components/ui/scroll-area';
import { ChatMessage, type ChatThreadItem } from './ChatMessage';

export interface ChatThreadProps {
  messages: ChatThreadItem[];
  isSending?: boolean;
  onInspectPreprocessing?: (text: string) => void;
  onRetry?: () => void;
}

/** Hilo de conversación con desplazamiento y región viva aria-live="polite" (DESIGN.md 5.3 y 6.5). */
export function ChatThread({
  messages,
  isSending = false,
  onInspectPreprocessing,
  onRetry,
}: ChatThreadProps) {
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' });
  }, [messages.length, isSending]);

  return (
    <ScrollArea className="h-[420px] rounded-md border border-border bg-subtle p-4">
      <div aria-live="polite" className="space-y-4">
        {messages.map((message) => (
          <ChatMessage
            key={message.id}
            message={message}
            onInspectPreprocessing={onInspectPreprocessing}
            onRetry={onRetry}
          />
        ))}

        {isSending && (
          <div className="flex items-center gap-2 text-xs text-text-secondary" role="status">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            <span>Consultando al asistente…</span>
          </div>
        )}
        <div ref={endRef} />
      </div>
    </ScrollArea>
  );
}
