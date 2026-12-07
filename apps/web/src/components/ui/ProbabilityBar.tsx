import { cn } from '@/lib/utils';
import { Progress } from './progress';

export interface ProbabilityBarProps {
  /** Probabilidad entre 0 y 1. */
  value: number;
  /** Umbral de decision entre 0 y 1; se dibuja como marca vertical. */
  threshold?: number;
  label?: string;
  className?: string;
}

/** Barra horizontal de 8 px con relleno solido y marca del umbral (DESIGN.md 5.2). */
export function ProbabilityBar({
  value,
  threshold,
  label = 'Probabilidad',
  className,
}: ProbabilityBarProps) {
  const clamped = Math.min(1, Math.max(0, value));
  const overThreshold = threshold !== undefined && clamped >= threshold;

  return (
    <div className={cn('flex items-center gap-3', className)}>
      <div className="relative w-full">
        <Progress
          value={clamped * 100}
          aria-label={label}
          indicatorClassName={overThreshold ? 'bg-threat-border' : 'bg-primary'}
        />
        {threshold !== undefined && (
          <span
            data-testid="threshold-mark"
            aria-hidden="true"
            className="absolute -top-1 h-4 w-0.5 bg-foreground"
            style={{ left: `${Math.min(1, Math.max(0, threshold)) * 100}%` }}
          />
        )}
      </div>
      <span className="w-14 shrink-0 text-right font-mono text-xs">
        {(clamped * 100).toFixed(1)}%
      </span>
    </div>
  );
}
