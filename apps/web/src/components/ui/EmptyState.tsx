import * as React from 'react';
import { Card } from './card';

export interface EmptyStateProps {
  icon: React.ReactNode;
  message: string;
  action?: React.ReactNode;
}

/** Icono de 24 px, una frase y accion sugerida opcional (DESIGN.md 4 y 5.2). */
export function EmptyState({ icon, message, action }: EmptyStateProps) {
  return (
    <Card variant="subtle" className="flex flex-col items-center gap-3 p-8 text-center">
      <span className="[&_svg]:h-6 [&_svg]:w-6" aria-hidden="true">
        {icon}
      </span>
      <p className="text-sm">{message}</p>
      {action}
    </Card>
  );
}
