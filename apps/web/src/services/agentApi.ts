import axios from 'axios';
import {
  AGENT_MAX_CHARS,
  AGENT_MAX_HISTORY,
  type AgentChatRequest,
  type AgentChatResponse,
} from './agentTypes';

export const resolveAgentBaseUrl = (): string => {
  // La URL del agente debe venir de VITE_AGENT_BASE_URL (archivo .env de la raíz); no hay valor por defecto.
  const baseUrl = import.meta.env.VITE_AGENT_BASE_URL || '';
  if (!baseUrl && import.meta.env.MODE !== 'test') {
    console.error(
      'VITE_AGENT_BASE_URL no está configurada: las llamadas al agente irán al origen de la web y fallarán.',
    );
  }
  return baseUrl;
};

export const agentClient = axios.create({
  baseURL: resolveAgentBaseUrl(),
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

export const sendAgentMessage = async (payload: AgentChatRequest): Promise<AgentChatResponse> => {
  const trimmed = payload.message.trim();
  if (!trimmed) {
    throw new Error('El mensaje no puede estar vacío.');
  }
  if (payload.message.length > AGENT_MAX_CHARS) {
    throw new Error(`El mensaje supera el límite de ${AGENT_MAX_CHARS} caracteres.`);
  }

  const boundedHistory = payload.history.slice(-AGENT_MAX_HISTORY);
  const { data } = await agentClient.post<AgentChatResponse>('/agent/chat', {
    message: payload.message,
    history: boundedHistory,
  });
  return data;
};
