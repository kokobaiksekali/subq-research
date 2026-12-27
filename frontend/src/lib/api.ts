import type {
  ChatMeta,
  ChatStreamBody,
  DocumentListResponse,
  DocumentMeta,
  Health,
  Message,
  ModelInfo,
  Project,
  Session,
  UsageTotals,
} from './types';

let configProvider: () => { backendUrl: string; apiKey: string } = () => ({
  backendUrl: 'http://127.0.0.1:8787',
  apiKey: '',
});

export function configureApi(provider: () => { backendUrl: string; apiKey: string }): void {
  configProvider = provider;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function baseUrl(): string {
  return configProvider().backendUrl.trim().replace(/\/+$/, '');
}

function authHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  const key = configProvider().apiKey.trim();
  if (key) headers.set('X-SubQ-Api-Key', key);
  return headers;
}

async function errorFromResponse(res: Response): Promise<ApiError> {
  let message = `Permintaan gagal (HTTP ${res.status}).`;
  try {
    const text = await res.text();
    if (text) {
      try {
        const data = JSON.parse(text) as { detail?: unknown; error?: { message?: string } };
        const detail = data.detail ?? data.error?.message ?? data;
        message = typeof detail === 'string' ? detail : JSON.stringify(detail);
      } catch {
        message = text.slice(0, 500);
      }
    }
  } catch {
    // Biarkan pesan default.
  }
  return new ApiError(res.status, message);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = baseUrl() + path;
  let res: Response;
  try {
    res = await fetch(url, { ...init, headers: authHeaders(init.headers) });
  } catch {
    throw new ApiError(
      0,
      `Tidak bisa menghubungi backend di ${baseUrl()}. Pastikan server berjalan dan URL backend benar.`,
    );
  }
  if (!res.ok) throw await errorFromResponse(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

async function requestText(path: string): Promise<string> {
  const url = baseUrl() + path;
  let res: Response;
  try {
    res = await fetch(url, { headers: authHeaders() });
  } catch {
    throw new ApiError(
      0,
      `Tidak bisa menghubungi backend di ${baseUrl()}. Pastikan server berjalan dan URL backend benar.`,
    );
  }
  if (!res.ok) throw await errorFromResponse(res);
  return await res.text();
}

function jsonBody(body: unknown): RequestInit {
  return {
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  };
}

export const api = {
  health: () => request<Health>('/api/health'),
  models: () => request<{ object: string; data: ModelInfo[] }>('/api/models'),

  listProjects: () => request<Project[]>('/api/projects'),
  createProject: (payload: {
    name: string;
    system_prompt?: string;
    model?: string;
    reasoning_effort?: string;
  }) => request<Project>('/api/projects', { method: 'POST', ...jsonBody(payload) }),
  updateProject: (
    id: string,
    payload: {
      name?: string;
      system_prompt?: string;
      model?: string;
      reasoning_effort?: string;
    },
  ) => request<Project>(`/api/projects/${id}`, { method: 'PATCH', ...jsonBody(payload) }),
  deleteProject: (id: string) =>
    request<{ deleted: boolean }>(`/api/projects/${id}`, { method: 'DELETE' }),
  projectUsage: (id: string) => request<UsageTotals>(`/api/projects/${id}/usage`),

  listDocuments: (projectId: string) =>
    request<DocumentListResponse>(`/api/projects/${projectId}/documents`),
  addTextDocument: (projectId: string, filename: string, text: string) =>
    request<DocumentMeta>(`/api/projects/${projectId}/documents/text`, {
      method: 'POST',
      ...jsonBody({ filename, text }),
    }),
  uploadDocument: (projectId: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<DocumentMeta>(`/api/projects/${projectId}/documents`, {
      method: 'POST',
      body: form,
    });
  },
  deleteDocument: (projectId: string, docId: string) =>
    request<{ deleted: boolean }>(`/api/projects/${projectId}/documents/${docId}`, {
      method: 'DELETE',
    }),

  listSessions: (projectId: string) =>
    request<Session[]>(`/api/projects/${projectId}/sessions`),
  createSession: (projectId: string, title: string) =>
    request<Session>(`/api/projects/${projectId}/sessions`, {
      method: 'POST',
      ...jsonBody({ title }),
    }),
  deleteSession: (sessionId: string) =>
    request<{ deleted: boolean }>(`/api/sessions/${sessionId}`, { method: 'DELETE' }),
  getMessages: (sessionId: string) =>
    request<Message[]>(`/api/sessions/${sessionId}/messages`),
  getSessionUsage: (sessionId: string) =>
    request<UsageTotals>(`/api/sessions/${sessionId}/usage`),
  exportSession: (sessionId: string): Promise<string> =>
    requestText(`/api/sessions/${sessionId}/export`),
};

export interface StreamHandlers {
  onDelta?: (content: string) => void;
  onMeta?: (meta: ChatMeta) => void;
  onError?: (error: ApiError) => void;
  onDone?: () => void;
}

export async function chatStream(
  sessionId: string,
  body: ChatStreamBody,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const url = `${baseUrl()}/api/sessions/${sessionId}/chat`;
  let res: Response;
  try {
    res = await fetch(url, {
      method: 'POST',
      headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ ...body, stream: true }),
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new ApiError(
      0,
      `Tidak bisa menghubungi backend di ${baseUrl()}. Pastikan server berjalan dan URL backend benar.`,
    );
  }

  if (!res.ok) {
    const error = await errorFromResponse(res);
    handlers.onError?.(error);
    throw error;
  }
  if (!res.body) throw new ApiError(500, 'Streaming tidak didukung oleh browser ini.');

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  const result: { error: ApiError | null } = { error: null };
  let buffer = '';
  let eventName = '';

  const processLine = (line: string) => {
    if (line === '') {
      eventName = '';
      return;
    }
    if (line.startsWith('event:')) {
      eventName = line.slice(6).trim();
      return;
    }
    if (!line.startsWith('data:')) return;

    const data = line.slice(5).trim();
    if (eventName === 'meta') {
      try {
        handlers.onMeta?.(JSON.parse(data) as ChatMeta);
      } catch {
        // Abaikan meta yang tidak valid.
      }
      return;
    }
    if (eventName === 'error') {
      try {
        const parsed = JSON.parse(data) as { status?: number; message?: string };
        result.error = new ApiError(
          parsed.status ?? 500,
          parsed.message ?? 'Terjadi kesalahan saat memproses jawaban.',
        );
      } catch {
        result.error = new ApiError(500, data || 'Terjadi kesalahan saat memproses jawaban.');
      }
      handlers.onError?.(result.error);
      return;
    }
    if (data === '[DONE]') return;

    try {
      const chunk = JSON.parse(data) as {
        choices?: { delta?: { content?: string } }[];
      };
      const delta = chunk.choices?.[0]?.delta?.content;
      if (delta) handlers.onDelta?.(delta);
    } catch {
      // Bukan chunk JSON SubQ; abaikan.
    }
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let newline = buffer.indexOf('\n');
      while (newline !== -1) {
        const line = buffer.slice(0, newline).replace(/\r$/, '');
        buffer = buffer.slice(newline + 1);
        processLine(line);
        newline = buffer.indexOf('\n');
      }
    }
    if (buffer) processLine(buffer.replace(/\r$/, ''));
  } finally {
    reader.releaseLock();
  }

  if (result.error) throw result.error;
  handlers.onDone?.();
}
