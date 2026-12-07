import React, { useEffect, useState } from 'react';
import { NLPDebugResponse, debugNLP } from '../services/api';
import { AlertCircle, Shield } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Skeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/EmptyState';
import { StepTabs, type Step } from '@/components/ui/StepTabs';
import { TokenChip } from '@/components/ui/TokenChip';
import sampleData from '@resources/example/samples.json';

interface NLPStepViewerProps {
  currentText?: string;
}

const DEFAULT_SAMPLE =
  sampleData.default_forensic_sample || (sampleData.samples && sampleData.samples[0]?.text) || '';

export const NLPStepViewer: React.FC<NLPStepViewerProps> = ({ currentText }) => {
  const [loading, setLoading] = useState<boolean>(false);
  const [debugData, setDebugData] = useState<NLPDebugResponse | null>(() => {
    try {
      const saved = localStorage.getItem('sms_sentinel_nlp_debug_data');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (debugData) {
      try {
        localStorage.setItem('sms_sentinel_nlp_debug_data', JSON.stringify(debugData));
      } catch {
        // Fallback for localStorage limits
      }
    } else {
      localStorage.removeItem('sms_sentinel_nlp_debug_data');
    }
  }, [debugData]);

  const fetchDebugInfo = async (textToDebug: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await debugNLP(textToDebug);
      setDebugData(data);
    } catch {
      setError('No fue posible obtener la traza forense del mensaje analizado.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (currentText && currentText.trim().length > 0) {
      fetchDebugInfo(currentText.trim());
    }
  }, [currentText]);

  const buildSteps = (data: NLPDebugResponse): Step[] => [
    {
      id: 'normalization',
      label: 'Normalización',
      content: (
        <div className="space-y-3 font-mono text-xs">
          <div className="flex items-center justify-between">
            <span className="text-text-secondary font-semibold">
              Normalización y Enmascaramiento de Vectores
            </span>
            <Badge variant="neutral">Normalizado</Badge>
          </div>
          <p className="text-muted-foreground text-xs leading-relaxed">
            Las entidades de ataque (URLs, números telefónicos de contacto e importes) se reemplazan
            por tokens sintéticos para preservar el patrón semántico sin sobredimensionar el
            vocabulario.
          </p>
          <Card variant="subtle" className="p-3 text-xs leading-relaxed text-foreground break-all">
            {data.normalized}
          </Card>
        </div>
      ),
    },
    {
      id: 'tokens',
      label: 'Tokens',
      content: (
        <div className="space-y-3 font-mono text-xs">
          <div className="flex items-center justify-between">
            <span className="text-text-secondary font-semibold">
              Segmentación Léxica Boundary-Safe
            </span>
            <Badge variant="neutral">{data.tokens.length} Tokens</Badge>
          </div>
          <p className="text-muted-foreground text-xs leading-relaxed">
            Segmentación con delimitación estricta de palabras que evita fracturas en tokens
            sintéticos protegidos.
          </p>
          <Card variant="subtle" className="flex flex-wrap gap-1.5 p-3 max-h-48 overflow-y-auto">
            {data.tokens.map((token, i) =>
              token.startsWith('TOKEN_') ? (
                <TokenChip
                  key={`${token}-${i}`}
                  token={token}
                  className="border-threat-border bg-threat-fill text-threat-text font-bold"
                />
              ) : (
                <TokenChip key={`${token}-${i}`} token={token} />
              ),
            )}
          </Card>
        </div>
      ),
    },
    {
      id: 'active-lexicon',
      label: 'Léxico Activo',
      content: (
        <div className="space-y-3 font-mono text-xs">
          <div className="flex items-center justify-between">
            <span className="text-text-secondary font-semibold">
              Léxico Depurado con Whitelist de Urgencia
            </span>
            <Badge variant="neutral">{data.no_stopwords.length} Términos</Badge>
          </div>
          <p className="text-muted-foreground text-xs leading-relaxed">
            Depuración de conectores vacíos en español, preservando explícitamente negaciones y
            disparadores léxicos de urgencia bancaria.
          </p>
          <Card variant="subtle" className="flex flex-wrap gap-1.5 p-3 max-h-48 overflow-y-auto">
            {data.no_stopwords.map((word, i) => (
              <Badge key={`${word}-${i}`} variant="outline">
                {word}
              </Badge>
            ))}
          </Card>
        </div>
      ),
    },
    {
      id: 'morphology',
      label: 'Morfología',
      content: (
        <div className="space-y-3 font-mono text-xs">
          <div className="flex items-center justify-between">
            <span className="text-text-secondary font-semibold">Raíces Léxicas Procesadas</span>
            <Badge variant="neutral">Lematización / Stemming</Badge>
          </div>
          <p className="text-muted-foreground text-xs leading-relaxed">
            Reducción morfológica determinista mediante Snowball Stemmer para consolidar variantes
            morfológicas y sufijos en raíces unificadas.
          </p>
          <Card variant="subtle" className="flex flex-wrap gap-1.5 p-3 max-h-48 overflow-y-auto">
            {data.stemmed_or_lemmatized.map((stem, i) => (
              <Badge key={`${stem}-${i}`} variant="info" className="font-bold">
                {stem}
              </Badge>
            ))}
          </Card>
        </div>
      ),
    },
    {
      id: 'tfidf',
      label: 'Pesos TF-IDF',
      content: (
        <div className="space-y-3 font-mono text-xs">
          <div className="flex items-center justify-between">
            <span className="text-text-secondary font-semibold">
              Ponderación TF-IDF y Factores de Relevancia
            </span>
            <Badge variant="neutral">Top Coeficientes</Badge>
          </div>
          <p className="text-muted-foreground text-xs leading-relaxed">
            Términos con mayor peso estadístico TF-IDF sublineal que definen el sesgo del
            clasificador hacia amenaza o legitimidad.
          </p>
          <Card variant="subtle" className="space-y-2 p-3">
            {data.tfidf_top_features.length === 0 ? (
              <p className="text-muted-foreground italic">
                No se registraron pesos significativos para este patrón.
              </p>
            ) : (
              data.tfidf_top_features.map((feat, i) => {
                const pct = Math.min(100, Math.round(feat.weight * 100));
                return (
                  <div key={`${feat.feature}-${i}`} className="flex items-center gap-3">
                    <span className="w-24 text-right text-foreground font-bold truncate">
                      {feat.feature}
                    </span>
                    <div className="flex-1 bg-card border border-border h-3.5 rounded overflow-hidden">
                      <div className="bg-primary h-full" style={{ width: `${pct}%` }} />
                    </div>
                    <span className="w-14 text-right text-text-secondary font-mono">
                      {feat.weight.toFixed(4)}
                    </span>
                  </div>
                );
              })
            )}
          </Card>
        </div>
      ),
    },
  ];

  const renderContent = () => {
    if (!currentText?.trim() && !debugData && !loading) {
      return (
        <EmptyState
          icon={<Shield className="text-primary" />}
          message="Inspector Forense de Señales Lingüísticas: analice un mensaje en el escáner superior para examinar el vector de ataque, enmascaramiento de entidades y ponderaciones léxicas en tiempo real."
          action={
            <Button variant="outline" size="sm" onClick={() => fetchDebugInfo(DEFAULT_SAMPLE)}>
              Cargar Muestra Forense
            </Button>
          }
        />
      );
    }

    if (loading) {
      return (
        <div
          className="space-y-3"
          aria-busy="true"
          aria-label="Extrayendo indicadores forenses y pesos del modelo"
        >
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-28 w-full" />
        </div>
      );
    }

    if (error) {
      return (
        <Alert variant="threat" className="py-3 text-xs font-mono">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      );
    }

    if (!debugData) return null;

    return <StepTabs steps={buildSteps(debugData)} defaultStep="normalization" />;
  };

  return (
    <Card className="p-5 font-mono">
      <div className="flex items-center justify-between border-b border-border pb-3 mb-4">
        <div>
          <h3 className="font-bold text-sm text-foreground flex items-center gap-2">
            <Shield className="w-4 h-4 text-primary" />
            Inspección Forense de Señales Lingüísticas
          </h3>
          <p className="text-xs text-muted-foreground mt-0.5">
            Trazabilidad del pipeline: enmascaramiento, tokens boundary-safe y coeficientes TF-IDF
          </p>
        </div>
        {debugData && (
          <Button
            variant="outline"
            size="sm"
            onClick={() =>
              currentText?.trim()
                ? fetchDebugInfo(currentText.trim())
                : fetchDebugInfo(DEFAULT_SAMPLE)
            }
          >
            Actualizar
          </Button>
        )}
      </div>

      {/* Contenido del Inspector */}
      {renderContent()}
    </Card>
  );
};
