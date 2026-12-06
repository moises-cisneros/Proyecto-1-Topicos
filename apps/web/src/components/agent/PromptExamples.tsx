import { Button } from '@/components/ui/button';
import defaultPrompts from '@resources/example/agent_prompts.json';

export interface PromptExampleItem {
  id: string;
  route: string;
  label: string;
  prompt: string;
}

export interface PromptExamplesProps {
  examples?: PromptExampleItem[];
  onSelect: (prompt: string) => void;
  disabled?: boolean;
}

/** Fila de chips de ejemplo que rellenan el compositor sin enviar (DESIGN.md 5.3 y 6.5). */
export function PromptExamples({
  examples = defaultPrompts.examples,
  onSelect,
  disabled = false,
}: PromptExamplesProps) {
  return (
    <div className="flex flex-wrap gap-2" aria-label="Ejemplos de consulta">
      {examples.map((item) => (
        <Button
          key={item.id}
          type="button"
          variant="outline"
          size="sm"
          disabled={disabled}
          onClick={() => onSelect(item.prompt)}
        >
          {item.label}
        </Button>
      ))}
    </div>
  );
}
