import axios from 'axios';
import {
  AGENT_MAX_CHARS,
  AGENT_MAX_HISTORY,
  type AgentChatRequest,
  type AgentChatResponse,
} from './agentTypes';

export const resolveAgentBaseUrl = (): string => {
  return import.meta.env.VITE_AGENT_BASE_URL || 'http://localhost:8091';
};

export const agentClient = axios.create({
  baseURL: resolveAgentBaseUrl(),
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

export const sendAgentMessage = async (
  payload: AgentChatRequest,
): Promise<AgentChatResponse> => {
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
