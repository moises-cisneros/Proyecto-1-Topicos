import { AlertTriangle, ShieldAlert, ShieldCheck } from 'lucide-react';
import { Badge } from './badge';

export type RiskLevel = 'BAJO' | 'MEDIO' | 'CRÍTICO';

const CONFIG = {
  BAJO: { variant: 'safe', Icon: ShieldCheck },
  MEDIO: { variant: 'info', Icon: AlertTriangle },
  CRÍTICO: { variant: 'threat', Icon: ShieldAlert },
} as const;

/** Insignia de nivel de riesgo: color, icono y texto a la vez (DESIGN.md 5.2 y 5.4). */
export function RiskBadge({ level, className }: { level: RiskLevel; className?: string }) {
  const { variant, Icon } = CONFIG[level];
  return (
    <Badge variant={variant} className={className}>
      <Icon className="h-4 w-4" aria-hidden="true" />
      {level}
    </Badge>
  );
}
