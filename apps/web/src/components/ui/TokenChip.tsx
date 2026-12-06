import { Badge } from './badge';

/** Marca tecnica (TOKEN_URL, TOKEN_TEL, TOKEN_NUM) en fuente tecnica (DESIGN.md 5.2). */
export function TokenChip({ token, className }: { token: string; className?: string }) {
  return (
    <Badge variant="outline" className={className}>
      {token}
    </Badge>
  );
}
