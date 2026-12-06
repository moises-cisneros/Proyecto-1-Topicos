import { Microscope } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { ProbabilityBar } from '@/components/ui/ProbabilityBar';
import { RiskBadge, type RiskLevel } from '@/components/ui/RiskBadge';
import { TokenChip } from '@/components/ui/TokenChip';
import type { Verdict } from '@/services/agentTypes';

export interface VerdictCardProps {
  verdict: Verdict;
  onInspectPreprocessing?: (text: string) => void;
  className?: string;
}

function normalizeRiskLevel(level: string): RiskLevel {
  const upper = level.toUpperCase();
  if (upper === 'CRÍTICO' || upper === 'CRITICO') return 'CRÍTICO';
  if (upper === 'MEDIO') return 'MEDIO';
  return 'BAJO';
}

/** Tarjeta de veredicto del clasificador dentro del chat (DESIGN.md 5.3). */
export function VerdictCard({ verdict, onInspectPreprocessing, className }: VerdictCardProps) {
  const isSpam = verdict.label.toLowerCase() === 'spam';

  return (
    <Card variant={isSpam ? 'threat' : 'safe'} className={className}>
      <CardHeader className="p-4 pb-2 flex flex-row items-center justify-between gap-2 space-y-0">
        <CardTitle className="text-base font-semibold tracking-tight">
          {isSpam ? 'SPAM / Phishing detectado' : 'Mensaje legítimo (HAM)'}
        </CardTitle>
        <RiskBadge level={normalizeRiskLevel(verdict.risk_level)} />
      </CardHeader>
      <CardContent className="p-4 pt-2 space-y-3">
        <ProbabilityBar
          value={verdict.spam_probability}
          threshold={0.5}
          label="Probabilidad de spam"
        />

        {verdict.detected_tokens.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {verdict.detected_tokens.map((token, index) => (
              <TokenChip key={`${token}-${index}`} token={token} />
            ))}
          </div>
        )}

        {onInspectPreprocessing && (
          <div className="pt-1">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => onInspectPreprocessing(verdict.text)}
              icon={<Microscope className="h-3.5 w-3.5" />}
            >
              Ver preprocesamiento
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
