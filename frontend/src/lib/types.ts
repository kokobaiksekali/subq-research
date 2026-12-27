export type Effort = 'low' | 'high' | 'max';

export type Tab = 'riset' | 'korpus' | 'sesi' | 'pengaturan';

export interface Settings {
  backendUrl: string;
  apiKey: string;
}

export interface Health {
  status: string;
  service: string;
  version: string;
  default_model: string;
  default_reasoning_effort: Effort;
  env_api_key_configured: boolean;
  db_path: string;
}

export interface ModelInfo {
  id: string;
  name?: string;
  object?: string;
  owned_by?: string;
}

export interface UsageTotals {
  prompt_tokens: number;
  cached_tokens: number;
  completion_tokens: number;
  reasoning_tokens: number;
  total_tokens: number;
  cost_usd: number;
  requests: number;
}

export interface CorpusStats {
  documents: number;
  chars: number;
  estimated_tokens: number;
}

export interface Project {
  id: string;
  name: string;
  system_prompt: string;
  model: string;
  reasoning_effort: Effort;
  created_at: string;
  updated_at: string;
  corpus?: CorpusStats;
  usage?: UsageTotals;
}

export interface DocumentMeta {
  id: string;
  project_id: string;
  filename: string;
  mime_type: string;
  pages: number;
  chars: number;
  estimated_tokens: number;
  sha256: string;
  created_at: string;
}

export interface DocumentListResponse {
  documents: DocumentMeta[];
  document_count: number;
  chars: number;
  estimated_tokens: number;
}

export interface Session {
  id: string;
  project_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  usage?: UsageTotals;
  messages?: number;
}

export interface Citation {
  id?: string;
  message_id?: string;
  claim: string;
  quote: string;
  source: string;
  page: string;
  verified: boolean;
  reason?: string;
  created_at?: string;
}

export interface Message {
  id: string;
  session_id: string;
  seq: number;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  reasoning?: string | null;
  model?: string | null;
  finish_reason?: string | null;
  prompt_tokens: number;
  cached_tokens: number;
  completion_tokens: number;
  reasoning_tokens: number;
  total_tokens: number;
  cost_usd: number;
  created_at: string;
  citations?: Citation[];
}

export interface Claim {
  claim: string;
  quote: string;
  source: string;
  page: string;
}

export interface StructuredAnswer {
  answer: string;
  claims: Claim[];
  insufficient_evidence: boolean;
  open_questions: string[];
}

export interface ChatMeta {
  message_id: string;
  usage: UsageTotals;
  citations: Citation[];
  model: string;
}

export interface ChatStreamBody {
  question: string;
  structured?: boolean;
  reasoning_effort?: Effort;
  model?: string;
  max_tokens?: number | null;
  include_history?: boolean;
}
