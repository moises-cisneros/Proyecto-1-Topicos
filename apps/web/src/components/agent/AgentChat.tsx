import { useRef, useState } from 'react';
import { Trash2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { sendAgentMessage } from '@/services/agentApi';
import {
  AGENT_MAX_HISTORY,
  type AgentRun,
  type HistoryTurn,
} from '@/services/agentTypes';
import { ChatComposer } from './ChatComposer';
import { type ChatThreadItem } from './ChatMessage';
import { ChatThread } from './ChatThread';
import { PromptExamples } from './PromptExamples';
import { RunTrace } from './RunTrace';

const WELCOME_MESSAGE: ChatThreadItem = {
  id: 'welcome',
  role: 'agent',
  content:
    'Hola, soy el asistente de SMS Sentinel. Pega un SMS para analizarlo o pregúntame sobre señales de phishing y smishing.',
};

export interface AgentChatProps {
  onInspectPreprocessing?: (text: string) => void;
}

/** Vista completa del asistente conversacional (DESIGN.md 5.3 y 6.5). */
export function AgentChat({ onInspectPreprocessing }: AgentChatProps) {
  const [messages, setMessages] = useState<ChatThreadItem[]>([WELCOME_MESSAGE]);
  const [inputValue, setInputValue] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [lastRun, setLastRun] = useState<AgentRun | null>(null);
  const [lastSubmittedMessage, setLastSubmittedMessage] = useState<string | null>(null);
  const [clearDialogOpen, setClearDialogOpen] = useState(false);

  const composerRef = useRef<HTMLTextAreaElement>(null);

  const hasConversation = messages.some((m) => m.id !== 'welcome');

  const buildHistory = (items: ChatThreadItem[]): HistoryTurn[] => {
    return items
      .filter((m) => m.id !== 'welcome' && !m.isError)
      .slice(-AGENT_MAX_HISTORY)
      .map((m) => ({ role: m.role, content: m.content }));
  };

  const executeSend = async (textToSend: string, appendUserMessage: boolean) => {
    const trimmed = textToSend.trim();
    if (!trimmed || isSending) return;

    const history = buildHistory(messages);
    setLastSubmittedMessage(textToSend);
    setIsSending(true);

    if (appendUserMessage) {
      const userItem: ChatThreadItem = {
        id: `user-${Date.now()}`,
        role: 'user',
        content: textToSend,
      };
      setMessages((prev) => [...prev, userItem]);
    }

    try {
      const response = await sendAgentMessage({
        message: textToSend,
        history,
      });

      setLastRun(response);
      if (appendUserMessage) {
        setInputValue('');
      }

      const agentItem: ChatThreadItem =
        response.route === 'tool_error'
          ? {
              id: `agent-${Date.now()}`,
              role: 'agent',
              route: response.route,
              content: response.reply,
              verdict: null,
              noticeTitle: 'Fallo del clasificador',
            }
          : {
              id: `agent-${Date.now()}`,
              role: 'agent',
              route: response.route,
              content: response.reply,
              verdict: response.verdict,
            };

      setMessages((prev) => [...prev, agentItem]);

      if (response.route === 'missing_info') {
        setTimeout(() => composerRef.current?.focus(), 0);
      }
    } catch {
      const errorItem: ChatThreadItem = {
        id: `error-${Date.now()}`,
        role: 'agent',
        isError: true,
        noticeTitle: 'Asistente no disponible',
        content:
          'No se pudo obtener respuesta del asistente. Puedes reintentar sin perder tu mensaje.',
      };
      setMessages((prev) => [...prev, errorItem]);
    } finally {
      setIsSending(false);
    }
  };

  const handleSend = () => {
    void executeSend(inputValue, true);
  };

  const handleRetry = () => {
    if (!lastSubmittedMessage) return;
    void executeSend(lastSubmittedMessage, false);
  };

  const handleConfirmClear = () => {
    setMessages([WELCOME_MESSAGE]);
    setLastRun(null);
    setLastSubmittedMessage(null);
    setClearDialogOpen(false);
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1fr_340px]">
      <Card className="flex flex-col">
        <CardHeader className="flex flex-row items-center justify-between gap-2 p-4 pb-3 space-y-0">
          <CardTitle className="text-lg font-semibold">Asistente</CardTitle>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={!hasConversation || isSending}
            onClick={() => setClearDialogOpen(true)}
            icon={<Trash2 className="h-3.5 w-3.5" />}
          >
            Limpiar
          </Button>
        </CardHeader>

        <CardContent className="p-4 pt-0 space-y-4">
          <ChatThread
            messages={messages}
            isSending={isSending}
            onInspectPreprocessing={onInspectPreprocessing}
            onRetry={handleRetry}
          />

          <PromptExamples
            disabled={isSending}
            onSelect={(prompt) => setInputValue(prompt)}
          />

          <ChatComposer
            inputRef={composerRef}
            value={inputValue}
            onChange={setInputValue}
            onSend={handleSend}
            disabled={isSending}
          />
        </CardContent>
      </Card>

      <aside className="space-y-4">
        <RunTrace run={lastRun} />
      </aside>

      <Dialog open={clearDialogOpen} onOpenChange={setClearDialogOpen}>
        <DialogContent size="sm">
          <DialogHeader>
            <DialogTitle>Limpiar conversación</DialogTitle>
            <DialogDescription>
              Se borrarán los mensajes del hilo actual y la traza de la última ejecución.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => setClearDialogOpen(false)}
            >
              Cancelar
            </Button>
            <Button
              type="button"
              variant="danger"
              size="sm"
              onClick={handleConfirmClear}
            >
              Confirmar
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
