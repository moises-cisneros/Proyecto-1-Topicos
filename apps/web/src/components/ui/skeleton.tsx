import * as React from 'react';
import { cn } from '@/lib/utils';

/** Marcador de carga en reposo: sin animacion de brillo (DESIGN.md 4.1). */
function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div aria-hidden="true" className={cn('rounded-md bg-subtle', className)} {...props} />;
}

export { Skeleton };
