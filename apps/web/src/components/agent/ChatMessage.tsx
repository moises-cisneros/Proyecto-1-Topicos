import { Card } from '@/components/ui/card';
import { AgentNotice } from './AgentNotice';
import { RouteBadge } from './RouteBadge';
import { VerdictCard } from './VerdictCard';
import type { AgentRoute, Verdict } from '@/services/agentTypes';

export interface ChatThreadItem {
  id: string;
  role: 'user' | 'agent';
  content: string;
  route?: AgentRoute;
  verdict?: Verdict | null;
  noticeTitle?: string;
  isError?: boolean;
}

export interface ChatMessageProps {
  message: ChatThreadItem;
  onInspectPreprocessing?: (text: string) => void;
  onRetry?: () => void;
}

/** Burbuja de mensaje del usuario (derecha, primary) o del asistente (izquierda, card). */
export function ChatMessage({
  message,
  onInspectPreprocessing,
  onRetry,
}: ChatMessageProps) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <Card className="max-w-[85%] border-primary bg-primary px-4 py-3 text-sm text-primary-foreground">
          <p className="whitespace-pre-wrap break-words">{message.content}</p>
        </Card>
      </div>
    );
  }

  const showNotice = message.isError || message.route === 'tool_error';

  return (
    <div className="flex justify-start">
      <Card className="max-w-[90%] space-y-3 p-4 text-sm">
        {message.route && (
          <div className="flex items-center gap-2">
            <RouteBadge route={message.route} />
          </div>
        )}

        {showNotice ? (
          <AgentNotice
            title={message.noticeTitle || 'No se pudo completar la consulta'}
            message={message.content}
            onRetry={onRetry}
          />
        ) : (
          <>
            <p className="whitespace-pre-wrap break-words text-foreground">{message.content}</p>
            {message.verdict && (
              <VerdictCard
                verdict={message.verdict}
                onInspectPreprocessing={onInspectPreprocessing}
              />
            )}
          </>
        )}
      </Card>
    </div>
  );
}
