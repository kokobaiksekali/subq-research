import { ApiError, api, chatStream, configureApi } from './api';
import { emptyUsage } from './format';
import type {
  CorpusStats,
  DocumentMeta,
  Effort,
  Message,
  ModelInfo,
  Project,
  Session,
  Settings,
  Tab,
  UsageTotals,
} from './types';

const SETTINGS_KEY = 'subq-research-settings-v1';
const LAST_PROJECT_KEY = 'subq-research-last-project';
const LAST_SESSION_KEY = 'subq-research-last-session';

export const DEFAULT_SYSTEM_PROMPT =
  'Kamu peneliti asisten. Jawab hanya berdasarkan korpus dokumen yang diberikan. ' +
  'Setiap klaim harus punya bukti: nama dokumen, halaman, dan kutipan verbatim singkat. ' +
  'Jika bukti tidak cukup, set insufficient_evidence=true dan jangan menebak.';

function defaultBackendUrl(): string {
  if (typeof location === 'undefined') return 'http://127.0.0.1:8787';
  if (location.port === '5173' || location.port === '4173') return 'http://127.0.0.1:8787';
  return location.origin;
}

function loadSettings(): Settings {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<Settings>;
      return {
        backendUrl: parsed.backendUrl || defaultBackendUrl(),
        apiKey: parsed.apiKey || '',
      };
    }
  } catch {
    // Pakai default kalau localStorage tidak bisa dibaca.
  }
  return { backendUrl: defaultBackendUrl(), apiKey: '' };
}

export const appState = $state({
  settings: loadSettings(),
  tab: 'riset' as Tab,
  health: { checked: false, ok: false, message: '' },
  models: [] as ModelInfo[],
  projects: [] as Project[],
  activeProjectId: '',
  documents: [] as DocumentMeta[],
  corpus: { documents: 0, chars: 0, estimated_tokens: 0 } as CorpusStats,
  sessions: [] as Session[],
  activeSessionId: '',
  messages: [] as Message[],
  usage: emptyUsage() as UsageTotals,
  loading: {
    projects: false,
    documents: false,
    sessions: false,
    messages: false,
    chat: false,
    upload: false,
  },
  error: '',
  notice: '',
  showNewProject: false,
  confirm: null as {
    title: string;
    message: string;
    confirmLabel: string;
    action: () => Promise<void>;
  } | null,
  streaming: { active: false, content: '', error: '' },
});

configureApi(() => appState.settings);

let activeController: AbortController | null = null;

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return String(err);
}

export function setTab(tab: Tab): void {
  appState.tab = tab;
}

export function persistSettings(): void {
  try {
    localStorage.setItem(
      SETTINGS_KEY,
      JSON.stringify({
        backendUrl: appState.settings.backendUrl,
        apiKey: appState.settings.apiKey,
      }),
    );
  } catch {
    // localStorage penuh/tertutup: abaikan.
  }
}

export function flashNotice(message: string): void {
  appState.notice = message;
  window.setTimeout(() => {
    if (appState.notice === message) appState.notice = '';
  }, 4000);
}

export async function checkHealth(): Promise<boolean> {
  try {
    const h = await api.health();
    appState.health = {
      checked: true,
      ok: true,
      message: `Terhubung ke ${h.service} v${h.version}. Model default: ${h.default_model}.`,
    };
    return true;
  } catch (err) {
    appState.health = { checked: true, ok: false, message: errorMessage(err) };
    return false;
  }
}

export async function loadModels(): Promise<void> {
  try {
    const res = await api.models();
    appState.models = res.data;
  } catch {
    appState.models = [];
  }
}

export async function bootstrap(): Promise<void> {
  const ok = await checkHealth();
  if (!ok) return;
  await loadModels();
  await loadProjects();
  const lastProject = localStorage.getItem(LAST_PROJECT_KEY);
  if (lastProject && appState.projects.some((p) => p.id === lastProject)) {
    await selectProject(lastProject);
  }
}

export async function loadProjects(): Promise<void> {
  appState.loading.projects = true;
  appState.error = '';
  try {
    appState.projects = await api.listProjects();
    if (
      appState.activeProjectId &&
      !appState.projects.some((p) => p.id === appState.activeProjectId)
    ) {
      appState.activeProjectId = '';
    }
  } catch (err) {
    appState.error = errorMessage(err);
  } finally {
    appState.loading.projects = false;
  }
}

export function activeProject(): Project | undefined {
  return appState.projects.find((p) => p.id === appState.activeProjectId);
}

export async function selectProject(projectId: string): Promise<void> {
  appState.activeProjectId = projectId;
  appState.activeSessionId = '';
  appState.messages = [];
  appState.streaming.error = '';
  try {
    localStorage.setItem(LAST_PROJECT_KEY, projectId);
  } catch {
    // abaikan
  }
  await Promise.all([loadDocuments(), loadSessions()]);
  const lastSession = localStorage.getItem(LAST_SESSION_KEY);
  if (lastSession && appState.sessions.some((s) => s.id === lastSession)) {
    await selectSession(lastSession);
  } else if (appState.sessions.length > 0) {
    await selectSession(appState.sessions[0].id);
  } else {
    appState.usage = emptyUsage();
  }
}

export async function loadDocuments(): Promise<void> {
  if (!appState.activeProjectId) return;
  appState.loading.documents = true;
  try {
    const res = await api.listDocuments(appState.activeProjectId);
    appState.documents = res.documents;
    appState.corpus = {
      documents: res.document_count,
      chars: res.chars,
      estimated_tokens: res.estimated_tokens,
    };
  } catch (err) {
    appState.error = errorMessage(err);
  } finally {
    appState.loading.documents = false;
  }
}

export async function loadSessions(): Promise<void> {
  if (!appState.activeProjectId) return;
  appState.loading.sessions = true;
  try {
    appState.sessions = await api.listSessions(appState.activeProjectId);
  } catch (err) {
    appState.error = errorMessage(err);
  } finally {
    appState.loading.sessions = false;
  }
}

export async function selectSession(sessionId: string): Promise<void> {
  appState.activeSessionId = sessionId;
  appState.streaming.error = '';
  try {
    localStorage.setItem(LAST_SESSION_KEY, sessionId);
  } catch {
    // abaikan
  }
  await loadMessages();
  await loadSessionUsage();
}

export async function loadMessages(): Promise<void> {
  if (!appState.activeSessionId) {
    appState.messages = [];
    return;
  }
  appState.loading.messages = true;
  try {
    appState.messages = await api.getMessages(appState.activeSessionId);
  } catch (err) {
    appState.error = errorMessage(err);
  } finally {
    appState.loading.messages = false;
  }
}

export async function loadSessionUsage(): Promise<void> {
  if (!appState.activeSessionId) {
    appState.usage = emptyUsage();
    return;
  }
  try {
    appState.usage = await api.getSessionUsage(appState.activeSessionId);
  } catch (err) {
    appState.error = errorMessage(err);
  }
}

export async function createProject(name: string, systemPrompt: string): Promise<void> {
  const created = await api.createProject({
    name: name.trim(),
    system_prompt: systemPrompt,
  });
  await loadProjects();
  await selectProject(created.id);
  flashNotice('Proyek dibuat.');
}

export async function saveProject(patch: {
  name?: string;
  system_prompt?: string;
  model?: string;
  reasoning_effort?: Effort;
}): Promise<void> {
  if (!appState.activeProjectId) return;
  await api.updateProject(appState.activeProjectId, patch);
  await loadProjects();
  flashNotice('Proyek disimpan.');
}

export async function requestDeleteProject(): Promise<void> {
  const project = activeProject();
  if (!project) return;
  appState.confirm = {
    title: 'Hapus proyek?',
    message: `Proyek "${project.name}" beserta seluruh dokumen dan sesinya akan dihapus permanen.`,
    confirmLabel: 'Hapus proyek',
    action: async () => {
      await api.deleteProject(project.id);
      appState.activeProjectId = '';
      appState.activeSessionId = '';
      appState.messages = [];
      appState.documents = [];
      appState.sessions = [];
      appState.usage = emptyUsage();
      await loadProjects();
      flashNotice('Proyek dihapus.');
    },
  };
}

export async function uploadFile(file: File): Promise<void> {
  if (!appState.activeProjectId) return;
  appState.loading.upload = true;
  appState.error = '';
  try {
    await api.uploadDocument(appState.activeProjectId, file);
    await loadDocuments();
    flashNotice(`Dokumen "${file.name}" ditambahkan.`);
  } finally {
    appState.loading.upload = false;
  }
}

export async function addTextDocument(filename: string, text: string): Promise<void> {
  if (!appState.activeProjectId) return;
  await api.addTextDocument(appState.activeProjectId, filename.trim(), text);
  await loadDocuments();
  flashNotice('Dokumen teks ditambahkan.');
}

export async function requestDeleteDocument(doc: DocumentMeta): Promise<void> {
  if (!appState.activeProjectId) return;
  appState.confirm = {
    title: 'Hapus dokumen?',
    message: `Dokumen "${doc.filename}" akan dihapus dari korpus proyek. Prefix korpus berubah, jadi cache prompt sesi lama tidak terpakai lagi.`,
    confirmLabel: 'Hapus dokumen',
    action: async () => {
      await api.deleteDocument(appState.activeProjectId, doc.id);
      await loadDocuments();
      flashNotice('Dokumen dihapus.');
    },
  };
}

export async function createSession(title: string): Promise<void> {
  if (!appState.activeProjectId) return;
  const created = await api.createSession(appState.activeProjectId, title.trim());
  await loadSessions();
  await selectSession(created.id);
  flashNotice('Sesi dibuat.');
}

export async function requestDeleteSession(session: Session): Promise<void> {
  appState.confirm = {
    title: 'Hapus sesi?',
    message: `Sesi "${session.title || 'tanpa judul'}" beserta riwayat pesannya akan dihapus permanen.`,
    confirmLabel: 'Hapus sesi',
    action: async () => {
      await api.deleteSession(session.id);
      if (appState.activeSessionId === session.id) {
        appState.activeSessionId = '';
        appState.messages = [];
        appState.usage = emptyUsage();
      }
      await loadSessions();
      if (!appState.activeSessionId && appState.sessions.length > 0) {
        await selectSession(appState.sessions[0].id);
      }
      flashNotice('Sesi dihapus.');
    },
  };
}

export async function exportCurrentSession(): Promise<void> {
  if (!appState.activeSessionId) return;
  try {
    const md = await api.exportSession(appState.activeSessionId);
    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `subq-riset-${appState.activeSessionId}.md`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    flashNotice('Ekspor Markdown diunduh.');
  } catch (err) {
    appState.error = errorMessage(err);
  }
}

export function stopStreaming(): void {
  activeController?.abort();
}

export async function sendMessage(
  question: string,
  options: { structured: boolean; reasoningEffort: Effort },
): Promise<void> {
  const text = question.trim();
  if (!text || !appState.activeSessionId || appState.streaming.active) return;

  const sessionId = appState.activeSessionId;
  const stamp = Date.now();
  const userId = `local-user-${stamp}`;
  const assistantId = `local-assistant-${stamp}`;
  const now = new Date().toISOString();

  appState.streaming.active = true;
  appState.streaming.content = '';
  appState.streaming.error = '';
  appState.error = '';
  appState.messages = [
    ...appState.messages,
    {
      id: userId,
      session_id: sessionId,
      seq: -2,
      role: 'user',
      content: text,
      prompt_tokens: 0,
      cached_tokens: 0,
      completion_tokens: 0,
      reasoning_tokens: 0,
      total_tokens: 0,
      cost_usd: 0,
      created_at: now,
    },
    {
      id: assistantId,
      session_id: sessionId,
      seq: -1,
      role: 'assistant',
      content: '',
      prompt_tokens: 0,
      cached_tokens: 0,
      completion_tokens: 0,
      reasoning_tokens: 0,
      total_tokens: 0,
      cost_usd: 0,
      created_at: now,
      citations: [],
    },
  ];

  activeController = new AbortController();
  let aborted = false;
  try {
    await chatStream(
      sessionId,
      {
        question: text,
        structured: options.structured,
        reasoning_effort: options.reasoningEffort,
      },
      {
        onDelta: (delta) => {
          appState.streaming.content += delta;
          const idx = appState.messages.findIndex((m) => m.id === assistantId);
          if (idx !== -1) {
            appState.messages[idx] = {
              ...appState.messages[idx],
              content: appState.streaming.content,
            };
          }
        },
        onMeta: (meta) => {
          const idx = appState.messages.findIndex((m) => m.id === assistantId);
          if (idx !== -1) {
            appState.messages[idx] = {
              ...appState.messages[idx],
              id: meta.message_id,
              prompt_tokens: meta.usage.prompt_tokens,
              cached_tokens: meta.usage.cached_tokens,
              completion_tokens: meta.usage.completion_tokens,
              reasoning_tokens: meta.usage.reasoning_tokens,
              total_tokens: meta.usage.total_tokens,
              cost_usd: meta.usage.cost_usd,
              citations: meta.citations,
              model: meta.model,
            };
          }
        },
        onError: (err) => {
          appState.streaming.error = err.message;
        },
      },
      activeController.signal,
    );
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      aborted = true;
      appState.streaming.error = 'Permintaan dihentikan.';
    } else {
      appState.streaming.error = errorMessage(err);
    }
  } finally {
    activeController = null;
    appState.streaming.active = false;
    // Beri waktu singkat bila request dihentikan agar backend selesai menyimpan partial.
    if (aborted) await new Promise((resolve) => setTimeout(resolve, 400));
    await loadMessages();
    await loadSessionUsage();
    await loadSessions();
    appState.streaming.content = '';
  }
}
