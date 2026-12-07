import * as React from 'react';
import * as ProgressPrimitive from '@radix-ui/react-progress';
import { cn } from '@/lib/utils';

export interface ProgressProps extends React.ComponentPropsWithoutRef<
  typeof ProgressPrimitive.Root
> {
  /** Muestra la etiqueta de porcentaje junto a la barra. */
  showLabel?: boolean;
  indicatorClassName?: string;
}

const Progress = React.forwardRef<React.ElementRef<typeof ProgressPrimitive.Root>, ProgressProps>(
  ({ className, indicatorClassName, value, showLabel = false, ...props }, ref) => {
    const pct = Math.min(100, Math.max(0, value ?? 0));
    return (
      <div className="flex items-center gap-3">
        <ProgressPrimitive.Root
          ref={ref}
          value={pct}
          className={cn('relative h-2 w-full overflow-hidden rounded-md bg-subtle', className)}
          {...props}
        >
          <ProgressPrimitive.Indicator
            className={cn(
              'h-full w-full flex-1 bg-primary transition-transform duration-150',
              indicatorClassName,
            )}
            style={{ transform: `translateX(-${100 - pct}%)` }}
          />
        </ProgressPrimitive.Root>
        {showLabel && <span className="w-12 text-right font-mono text-xs">{pct.toFixed(0)}%</span>}
      </div>
    );
  },
);
Progress.displayName = ProgressPrimitive.Root.displayName;

export { Progress };
