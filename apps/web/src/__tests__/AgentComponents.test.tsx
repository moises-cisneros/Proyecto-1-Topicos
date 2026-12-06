import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { RouteBadge } from '@/components/agent/RouteBadge';
import { AgentNotice } from '@/components/agent/AgentNotice';
import { VerdictCard } from '@/components/agent/VerdictCard';
import { ToolCallItem } from '@/components/agent/ToolCallItem';
import { RunTrace } from '@/components/agent/RunTrace';
import { ChatComposer } from '@/components/agent/ChatComposer';
import type { AgentChatResponse, AgentRoute, ToolCall, Verdict } from '@/services/agentTypes';

describe('RouteBadge', () => {
  const routes: Array<{ route: AgentRoute; text: RegExp }> = [
    { route: 'analyze', text: /análisis/i },
    { route: 'question', text: /pregunta/i },
    { route: 'missing_info', text: /datos faltantes/i },
    { route: 'out_of_scope', text: /fuera de alcance/i },
    { route: 'tool_error', text: /fallo/i },
    { route: 'fallback', text: /respaldo/i },
  ];

  it.each(routes)('renderiza la insignia de la ruta $route sin usar estilo threat', ({ route, text }) => {
    const { container } = render(<RouteBadge route={route} />);
    expect(screen.getByText(text)).toBeInTheDocument();
    expect(container.firstChild).not.toHaveClass('bg-threat-fill');
  });
});

describe('AgentNotice', () => {
  it('muestra un aviso neutro (sin rojo de amenaza) y permite reintentar', async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();

    render(
      <AgentNotice
        title="Asistente no disponible"
        message="No se pudo conectar con el servicio."
        onRetry={onRetry}
      />,
    );

    const alert = screen.getByRole('alert');
    expect(alert).not.toHaveClass('bg-threat-fill');
    expect(screen.getByText('Asistente no disponible')).toBeInTheDocument();
    expect(screen.getByText('No se pudo conectar con el servicio.')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /reintentar/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

describe('VerdictCard', () => {
  const spamVerdict: Verdict = {
    label: 'spam',
    spam_probability: 0.94,
    ham_probability: 0.06,
    risk_level: 'CRÍTICO',
    detected_tokens: ['TOKEN_URL', 'TOKEN_TEL'],
    text: 'Tu cuenta fue bloqueada, entra a http://phish.test o llama al 5551234',
  };

  it('muestra etiqueta, probabilidad, riesgo, tokens y dispara Ver preprocesamiento', async () => {
    const user = userEvent.setup();
    const onInspect = vi.fn();

    render(<VerdictCard verdict={spamVerdict} onInspectPreprocessing={onInspect} />);

    expect(screen.getByText(/spam/i)).toBeInTheDocument();
    expect(screen.getByText('94.0%')).toBeInTheDocument();
    expect(screen.getByText('CRÍTICO')).toBeInTheDocument();
    expect(screen.getByText('TOKEN_URL')).toBeInTheDocument();
    expect(screen.getByText('TOKEN_TEL')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /ver preprocesamiento/i }));
    expect(onInspect).toHaveBeenCalledWith(spamVerdict.text);
  });
});

describe('ToolCallItem', () => {
  const toolCall: ToolCall = {
    name: 'classify_message',
    arguments: { text: 'Hola mundo' },
    status: 'ok',
    result: null,
    latency_ms: 14.3,
  };

  it('muestra nombre, estado, latencia y permite desplegar argumentos', async () => {
    const user = userEvent.setup();
    render(<ToolCallItem toolCall={toolCall} />);

    expect(screen.getByText('classify_message')).toBeInTheDocument();
    expect(screen.getByText('14.3 ms')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /classify_message/i }));
    expect(screen.getByText(/"text": "Hola mundo"/)).toBeInTheDocument();
  });
});

describe('RunTrace', () => {
  it('muestra ruta, modelo, latencia y herramientas de la ultima ejecucion', () => {
    const run: AgentChatResponse = {
      reply: 'Resultado listo.',
      route: 'analyze',
      verdict: null,
      tool_calls: [
        {
          name: 'classify_message',
          arguments: { text: 'SMS' },
          status: 'ok',
          result: null,
          latency_ms: 10,
        },
      ],
      run_id: 'run-1',
      model: 'gpt-4o-mini',
      latency_ms: 120.5,
    };

    render(<RunTrace run={run} />);
    expect(screen.getByText('gpt-4o-mini')).toBeInTheDocument();
    expect(screen.getByText('120.5 ms')).toBeInTheDocument();
    expect(screen.getByText('classify_message')).toBeInTheDocument();
  });

  it('indica cuando no hay herramientas ejecutadas', () => {
    const run: AgentChatResponse = {
      reply: 'Respuesta directa.',
      route: 'question',
      verdict: null,
      tool_calls: [],
      run_id: 'run-2',
      model: 'gpt-4o-mini',
      latency_ms: 55.0,
    };

    render(<RunTrace run={run} />);
    expect(screen.getByText(/sin herramientas/i)).toBeInTheDocument();
  });
});

describe('ChatComposer', () => {
  it('pasa el contador a threat-text y deshabilita Enviar al superar 1000 caracteres', () => {
    const oversized = 'x'.repeat(1001);
    render(
      <ChatComposer
        value={oversized}
        onChange={vi.fn()}
        onSend={vi.fn()}
      />,
    );

    const counter = screen.getByTestId('composer-counter');
    expect(counter).toHaveTextContent('1001 / 1000');
    expect(counter).toHaveClass('text-threat-text');
    expect(screen.getByRole('button', { name: /enviar/i })).toBeDisabled();
  });

  it('envia con Enter y permite salto de linea con Mayus+Enter', async () => {
    const user = userEvent.setup();
    const onSend = vi.fn();

    render(
      <ChatComposer
        value="Analiza este mensaje"
        onChange={vi.fn()}
        onSend={onSend}
      />,
    );

    const textarea = screen.getByRole('textbox');
    await user.type(textarea, '{Shift>}{Enter}{/Shift}');
    expect(onSend).not.toHaveBeenCalled();

    await user.type(textarea, '{Enter}');
    expect(onSend).toHaveBeenCalledTimes(1);
  });
});
