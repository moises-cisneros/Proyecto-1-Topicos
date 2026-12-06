import * as React from 'react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './tabs';

export interface Step {
  id: string;
  label: string;
  content: React.ReactNode;
}

/** Pestanas numeradas ("01. Normalización") con contenido por paso (DESIGN.md 5.2). */
export function StepTabs({ steps, defaultStep }: { steps: Step[]; defaultStep?: string }) {
  return (
    <Tabs defaultValue={defaultStep ?? steps[0]?.id}>
      <TabsList aria-label="Pasos del preprocesamiento">
        {steps.map((step, index) => (
          <TabsTrigger key={step.id} value={step.id}>
            {String(index + 1).padStart(2, '0')}. {step.label}
          </TabsTrigger>
        ))}
      </TabsList>
      {steps.map((step) => (
        <TabsContent key={step.id} value={step.id} className="font-mono">
          {step.content}
        </TabsContent>
      ))}
    </Tabs>
  );
}
