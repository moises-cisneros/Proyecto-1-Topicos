import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const badgeVariants = cva(
  'inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 font-mono text-xs font-medium',
  {
    variants: {
      variant: {
        neutral: 'border-border bg-subtle text-text-secondary',
        info: 'border-primary bg-subtle text-foreground',
        threat: 'border-threat-border bg-threat-fill text-threat-text',
        safe: 'border-safe-border bg-safe-fill text-safe-text',
        outline: 'border-input bg-transparent text-foreground',
      },
    },
    defaultVariants: { variant: 'neutral' },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
