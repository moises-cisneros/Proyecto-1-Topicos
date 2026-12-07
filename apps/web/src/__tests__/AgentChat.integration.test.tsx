import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AgentChat } from '@/components/agent/AgentChat';
import { agentClient } from '@/services/agentApi';
import {
  AGENT_MAX_CHARS,
  type AgentChatRequest,
  type AgentChatResponse,
} from '@/services/agentTypes';

let server: http.Server;
let baseUrl: string;
let nextHandler: (reqBody: AgentChatRequest) => Promise<{ status: number; body: unknown }>;

beforeAll(async () => {
  server = http.createServer((req, res) => {
    res.setHeader('Access-Control-Allow-Origin', '*');
    res.setHeader('Access-Control-Allow-Methods', 'POST, OPTIONS');
    res.setHeader('Access-Control-Allow-Headers', 'Content-Type');

    if (req.method === 'OPTIONS') {
      res.writeHead(204);
      res.end();
      return;
    }

    if (req.method === 'POST' && req.url === '/agent/chat') {
      const chunks: Buffer[] = [];
      req.on('data', (chunk) => chunks.push(Buffer.from(chunk)));
      req.on('end', async () => {
        try {
          const parsed = JSON.parse(Buffer.concat(chunks).toString('utf-8')) as AgentChatRequest;
          const result = await nextHandler(parsed);
          res.writeHead(result.status, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify(result.body));
        } catch (err) {
          res.writeHead(500, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ detail: String(err) }));
        }
      });
      return;
    }
    res.writeHead(404);
    res.end();
  });

  await new Promise<void>((resolve) => {
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address() as AddressInfo;
      baseUrl = `http://127.0.0.1:${addr.port}`;
      agentClient.defaults.baseURL = baseUrl;
      resolve();
    });
  });
});

afterAll(async () => {
  await new Promise<void>((resolve) => server.close(() => resolve()));
});

beforeEach(() => {
  nextHandler = async () => ({
    status: 200,
    body: {
      reply: 'Respuesta por defecto',
      route: 'question',
      verdict: null,
      tool_calls: [],
      run_id: 'run-default',
      model: 'gpt-4o-mini',
      latency_ms: 25,
    } satisfies AgentChatResponse,
  });
});

describe('AgentChat (integración con servidor HTTP simulado)', () => {
  it('estado Inicial: muestra bienvenida y chips que rellenan el compositor sin enviar', async () => {
    const user = userEvent.setup();
    render(<AgentChat />);

    expect(screen.getByText(/asistente de SMS Sentinel/i)).toBeInTheDocument();
    const chip = screen.getByRole('button', { name: /analizar sms sospechoso/i });
    await user.click(chip);

    const textarea = screen.getByRole('textbox') as HTMLTextAreaElement;
    expect(textarea.value).toContain('Tu cuenta bancaria fue suspendida');
    expect(screen.queryByText('Última ejecución')).toBeInTheDocument();
  });

  it('estado Enviando y Análisis: muestra Spinner, luego VerdictCard, RunTrace y abre preprocesamiento', async () => {
    const user = userEvent.setup();
    const onInspect = vi.fn();
    let releaseResponse!: () => void;

    nextHandler = async () => {
      await new Promise<void>((resolve) => {
        releaseResponse = resolve;
      });
      return {
        status: 200,
        body: {
          reply: 'El SMS presenta indicadores claros de smishing.',
          route: 'analyze',
          verdict: {
            label: 'spam',
            spam_probability: 0.96,
            ham_probability: 0.04,
            risk_level: 'CRÍTICO',
            detected_tokens: ['TOKEN_URL'],
            text: 'Verifica tu cuenta en http://phish.example',
          },
          tool_calls: [
            {
              name: 'classify_message',
              arguments: { text: 'Verifica tu cuenta en http://phish.example' },
              status: 'ok',
              result: null,
              latency_ms: 11.4,
            },
          ],
          run_id: 'run-analyze',
          model: 'gpt-4o-mini',
          latency_ms: 140.0,
        } satisfies AgentChatResponse,
      };
    };

    render(<AgentChat onInspectPreprocessing={onInspect} />);
    await user.type(screen.getByRole('textbox'), 'Verifica tu cuenta en http://phish.example');
    await user.click(screen.getByRole('button', { name: /enviar/i }));

    expect(await screen.findByText(/consultando al asistente/i)).toBeInTheDocument();
    expect(screen.getByRole('textbox')).toBeDisabled();

    releaseResponse();

    expect(await screen.findByText(/SPAM \/ Phishing detectado/i)).toBeInTheDocument();
    expect(screen.getAllByText('Análisis').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('classify_message')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /ver preprocesamiento/i }));
    expect(onInspect).toHaveBeenCalledWith('Verifica tu cuenta en http://phish.example');
  });

  it('estados Pregunta, Datos faltantes y Fuera de alcance', async () => {
    const user = userEvent.setup();
    render(<AgentChat />);

    // Pregunta
    nextHandler = async () => ({
      status: 200,
      body: {
        reply: 'El enmascaramiento de URLs reemplaza enlaces por TOKEN_URL.',
        route: 'question',
        verdict: null,
        tool_calls: [],
        run_id: 'run-q',
        model: 'gpt-4o-mini',
        latency_ms: 42.1,
      } satisfies AgentChatResponse,
    });

    await user.type(screen.getByRole('textbox'), '¿Cómo funciona TOKEN_URL?');
    await user.click(screen.getByRole('button', { name: /enviar/i }));
    expect(await screen.findByText(/enmascaramiento de URLs/i)).toBeInTheDocument();
    expect(screen.getByText(/sin herramientas ejecutadas/i)).toBeInTheDocument();

    // Datos faltantes -> devuelve foco al compositor
    nextHandler = async () => ({
      status: 200,
      body: {
        reply: 'Por favor comparte el texto del SMS que quieres analizar.',
        route: 'missing_info',
        verdict: null,
        tool_calls: [],
        run_id: 'run-m',
        model: 'gpt-4o-mini',
        latency_ms: 30.0,
      } satisfies AgentChatResponse,
    });

    await user.type(screen.getByRole('textbox'), 'Analiza un mensaje');
    await user.click(screen.getByRole('button', { name: /enviar/i }));
    expect(await screen.findByText(/comparte el texto del SMS/i)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('textbox')).toHaveFocus());

    // Fuera de alcance
    nextHandler = async () => ({
      status: 200,
      body: {
        reply: 'Solo puedo ayudarte con análisis de SMS y detección de phishing.',
        route: 'out_of_scope',
        verdict: null,
        tool_calls: [],
        run_id: 'run-o',
        model: 'gpt-4o-mini',
        latency_ms: 20.0,
      } satisfies AgentChatResponse,
    });

    await user.type(screen.getByRole('textbox'), '¿Cuál es la capital de Francia?');
    await user.click(screen.getByRole('button', { name: /enviar/i }));
    expect(await screen.findByText(/solo puedo ayudarte/i)).toBeInTheDocument();
    expect(screen.getAllByText('Fuera de alcance').length).toBeGreaterThanOrEqual(1);
  });

  it('estado Fallo del clasificador (tool_error): muestra AgentNotice neutro sin VerdictCard y permite Reintentar', async () => {
    const user = userEvent.setup();
    nextHandler = async () => ({
      status: 200,
      body: {
        reply: 'El servicio de clasificación tardó demasiado en responder.',
        route: 'tool_error',
        verdict: null,
        tool_calls: [
          {
            name: 'classify_message',
            arguments: { text: 'Hola' },
            status: 'timeout',
            result: null,
            latency_ms: 5000,
          },
        ],
        run_id: 'run-err',
        model: 'gpt-4o-mini',
        latency_ms: 5010,
      } satisfies AgentChatResponse,
    });

    render(<AgentChat />);
    await user.type(screen.getByRole('textbox'), 'Analiza: Hola');
    await user.click(screen.getByRole('button', { name: /enviar/i }));

    expect(await screen.findByText('Fallo del clasificador')).toBeInTheDocument();
    const alert = screen.getByRole('alert');
    expect(alert).not.toHaveClass('bg-threat-fill');
    expect(screen.queryByText(/SPAM \/ Phishing detectado/i)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /reintentar/i })).toBeInTheDocument();
  });

  it('estado Asistente no disponible: muestra AgentNotice neutro, conserva el texto escrito y permite Reintentar', async () => {
    const user = userEvent.setup();
    nextHandler = async () => ({
      status: 503,
      body: { detail: 'Service Unavailable' },
    });

    render(<AgentChat />);
    const textarea = screen.getByRole('textbox') as HTMLTextAreaElement;
    await user.type(textarea, 'Mensaje que debe conservarse');
    await user.click(screen.getByRole('button', { name: /enviar/i }));

    expect(await screen.findByText('Asistente no disponible')).toBeInTheDocument();
    expect(screen.getByRole('alert')).not.toHaveClass('bg-threat-fill');
    expect(textarea.value).toBe('Mensaje que debe conservarse');

    // Al reintentar con el servicio recuperado, responde correctamente
    nextHandler = async () => ({
      status: 200,
      body: {
        reply: 'Recuperado correctamente.',
        route: 'question',
        verdict: null,
        tool_calls: [],
        run_id: 'run-recovered',
        model: 'gpt-4o-mini',
        latency_ms: 18,
      } satisfies AgentChatResponse,
    });

    await user.click(screen.getByRole('button', { name: /reintentar/i }));
    expect(await screen.findByText('Recuperado correctamente.')).toBeInTheDocument();
  });

  it('estado Límite excedido y diálogo de Limpiar conversación', async () => {
    const user = userEvent.setup();
    render(<AgentChat />);

    const textarea = screen.getByRole('textbox');
    await user.click(textarea);
    // Pegamos texto largo directamente para no hacer 1001 keystrokes
    await user.paste('a'.repeat(AGENT_MAX_CHARS + 1));

    const counter = screen.getByTestId('composer-counter');
    expect(counter).toHaveClass('text-threat-text');
    expect(screen.getByRole('button', { name: /enviar/i })).toBeDisabled();

    // Enviamos un mensaje válido y luego probamos Limpiar con confirmación
    await user.clear(textarea);
    await user.type(textarea, 'Hola');
    await user.click(screen.getByRole('button', { name: /enviar/i }));
    expect(await screen.findByText('Respuesta por defecto')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /limpiar/i }));
    expect(screen.getByText('Limpiar conversación')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /confirmar/i }));
    expect(screen.queryByText('Respuesta por defecto')).not.toBeInTheDocument();
  });
});
