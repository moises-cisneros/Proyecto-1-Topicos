import { AlertCircle, RotateCcw } from 'lucide-react';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';

export interface AgentNoticeProps {
  title: string;
  message: string;
  onRetry?: () => void;
  className?: string;
}

/** Aviso neutro dentro del hilo (DESIGN.md 5.3 y 6.5). No usa rojo de amenaza. */
export function AgentNotice({ title, message, onRetry, className }: AgentNoticeProps) {
  return (
    <Alert variant="neutral" className={className}>
      <AlertCircle className="h-4 w-4 text-text-secondary" aria-hidden="true" />
      <div className="flex-1 space-y-2">
        <AlertTitle>{title}</AlertTitle>
        <AlertDescription className="text-text-secondary">{message}</AlertDescription>
        {onRetry && (
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={onRetry}
            icon={<RotateCcw className="h-3.5 w-3.5" />}
          >
            Reintentar
          </Button>
        )}
      </div>
    </Alert>
  );
}
