import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AGENT_MAX_CHARS, AGENT_MAX_HISTORY, type AgentChatResponse } from '@/services/agentTypes';
import { agentClient, resolveAgentBaseUrl, sendAgentMessage } from '@/services/agentApi';

describe('agentApi', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('usa el endpoint POST /agent/chat con timeout de 30s y baseURL resuelta por entorno', () => {
    expect(agentClient.defaults.timeout).toBe(30000);
    expect(agentClient.defaults.baseURL).toBe(resolveAgentBaseUrl());
  });

  it('toma la URL del agente de VITE_AGENT_BASE_URL y no tiene valor por defecto', () => {
    vi.stubEnv('VITE_AGENT_BASE_URL', 'http://agent.example');
    expect(resolveAgentBaseUrl()).toBe('http://agent.example');

    vi.stubEnv('VITE_AGENT_BASE_URL', '');
    expect(resolveAgentBaseUrl()).toBe('');
    vi.unstubAllEnvs();
  });

  it('envia el mensaje y recorta el historial a AGENT_MAX_HISTORY turnos', async () => {
    const mockResponse: AgentChatResponse = {
      reply: 'Mensaje clasificado como spam.',
      route: 'analyze',
      verdict: {
        label: 'spam',
        spam_probability: 0.92,
        ham_probability: 0.08,
        risk_level: 'CRÍTICO',
        detected_tokens: ['TOKEN_URL'],
        text: 'Gana un premio en http://bit.ly/x',
      },
      tool_calls: [
        {
          name: 'classify_message',
          arguments: { text: 'Gana un premio en http://bit.ly/x' },
          status: 'ok',
          result: null,
          latency_ms: 12.5,
        },
      ],
      run_id: 'run-123',
      model: 'gpt-4o-mini',
      latency_ms: 145.2,
    };

    const postSpy = vi.spyOn(agentClient, 'post').mockResolvedValueOnce({ data: mockResponse });

    const longHistory = Array.from({ length: AGENT_MAX_HISTORY + 4 }, (_, i) => ({
      role: i % 2 === 0 ? ('user' as const) : ('agent' as const),
      content: `Turno ${i}`,
    }));

    const result = await sendAgentMessage({
      message: 'Gana un premio en http://bit.ly/x',
      history: longHistory,
    });

    expect(postSpy).toHaveBeenCalledTimes(1);
    const [url, body] = postSpy.mock.calls[0];
    expect(url).toBe('/agent/chat');
    expect(body).toEqual({
      message: 'Gana un premio en http://bit.ly/x',
      history: longHistory.slice(-AGENT_MAX_HISTORY),
    });
    expect(result).toEqual(mockResponse);
  });

  it('rechaza mensajes que superen AGENT_MAX_CHARS sin llamar a la red', async () => {
    const postSpy = vi.spyOn(agentClient, 'post');
    const oversized = 'a'.repeat(AGENT_MAX_CHARS + 1);

    await expect(sendAgentMessage({ message: oversized, history: [] })).rejects.toThrow();
    expect(postSpy).not.toHaveBeenCalled();
  });
});
