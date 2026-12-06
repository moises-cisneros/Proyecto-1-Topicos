import { Card } from './card';
import { cn } from '@/lib/utils';

export interface MetricTileProps {
  label: string;
  value: string;
  note?: string;
  className?: string;
}

/** Valor grande, etiqueta y nota opcional (DESIGN.md 5.2). */
export function MetricTile({ label, value, note, className }: MetricTileProps) {
  return (
    <Card className={cn('flex flex-col gap-1 p-4', className)}>
      <span className="text-sm text-text-secondary">{label}</span>
      <span className="font-mono text-3xl font-bold leading-9">{value}</span>
      {note && <span className="text-xs text-muted-foreground">{note}</span>}
    </Card>
  );
}
