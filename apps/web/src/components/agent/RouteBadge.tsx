import {
  AlertTriangle,
  Ban,
  HelpCircle,
  MessageSquare,
  Search,
  type LucideIcon,
} from 'lucide-react';
import { Badge, type BadgeProps } from '@/components/ui/badge';
import type { AgentRoute } from '@/services/agentTypes';

const ROUTE_CONFIG: Record<
  AgentRoute,
  { label: string; variant: BadgeProps['variant']; Icon: LucideIcon }
> = {
  analyze: { label: 'Análisis', variant: 'info', Icon: Search },
  question: { label: 'Pregunta', variant: 'neutral', Icon: MessageSquare },
  missing_info: { label: 'Datos faltantes', variant: 'neutral', Icon: HelpCircle },
  out_of_scope: { label: 'Fuera de alcance', variant: 'outline', Icon: Ban },
  tool_error: { label: 'Fallo de herramienta', variant: 'neutral', Icon: AlertTriangle },
  fallback: { label: 'Respaldo', variant: 'neutral', Icon: AlertTriangle },
};

export interface RouteBadgeProps {
  route: AgentRoute;
  className?: string;
}

/** Insignia de ruta del asistente (DESIGN.md 5.3). Nunca usa variante threat. */
export function RouteBadge({ route, className }: RouteBadgeProps) {
  const { label, variant, Icon } = ROUTE_CONFIG[route];
  return (
    <Badge variant={variant} className={className}>
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      {label}
    </Badge>
  );
}
