// Contract types of the agent service. Mirrors apps/agent/schemas.py and apps/agent/limits.py.
// Any rename must also be applied to scripts/contract_map.py in the same pull request.

export const AGENT_MAX_CHARS = 1000;
export const AGENT_MAX_HISTORY = 6;

export type AgentRoute =
  'analyze' | 'question' | 'missing_info' | 'out_of_scope' | 'tool_error' | 'fallback';

export interface HistoryTurn {
  role: 'user' | 'agent';
  content: string;
}

export interface Verdict {
  label: string;
  spam_probability: number;
  ham_probability: number;
  risk_level: string;
  detected_tokens: string[];
  text: string;
}

export interface ToolCall {
  name: 'classify_message';
  arguments: Record<string, unknown>;
  status: 'ok' | 'error' | 'timeout';
  result: Verdict | null;
  latency_ms: number;
}

export interface AgentChatRequest {
  message: string;
  history: HistoryTurn[];
}

export interface AgentChatResponse {
  reply: string;
  route: AgentRoute;
  verdict: Verdict | null;
  tool_calls: ToolCall[];
  run_id: string;
  model: string;
  latency_ms: number;
  /** Set to 'llm_unavailable' when the LLM provider failed and the reply is a fallback. */
  error?: string | null;
}

export type AgentRun = AgentChatResponse;
