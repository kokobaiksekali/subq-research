import type { StructuredAnswer, UsageTotals } from './types';

export function formatNumber(value: number | null | undefined): string {
  return new Intl.NumberFormat('id-ID').format(value ?? 0);
}

export function formatUsd(value: number | null | undefined): string {
  const n = value ?? 0;
  if (n === 0) return '$0';
  return '$' + n.toFixed(6);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString('id-ID', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function parseStructuredAnswer(content: string): StructuredAnswer | null {
  if (!content) return null;
  try {
    const data = JSON.parse(content) as Partial<StructuredAnswer>;
    if (
      data &&
      typeof data === 'object' &&
      typeof data.answer === 'string' &&
      Array.isArray(data.claims)
    ) {
      return {
        answer: data.answer,
        claims: data.claims,
        insufficient_evidence: Boolean(data.insufficient_evidence),
        open_questions: Array.isArray(data.open_questions) ? data.open_questions : [],
      };
    }
  } catch {
    return null;
  }
  return null;
}

const PAGE_RE = /^\s*(?:halaman|hlm\.?|p\.|page)?\s*(\d{1,4})\s*(?:[-\u2013]\s*(\d{1,4}))?\s*$/i;
const SOURCE_PAGE_SUFFIX_RE = /[,;]?\s*(?:halaman|hlm\.?|p\.|page)\s*\d+\s*$/i;

export function cleanPage(value: string | null | undefined): string {
  const match = PAGE_RE.exec(value ?? '');
  if (!match) return '';
  return match[2] ? `${match[1]}-${match[2]}` : match[1];
}

export function cleanSource(value: string | null | undefined): string {
  const text = (value ?? '').replace(/\s+/g, ' ').trim();
  const cleaned = text.replace(SOURCE_PAGE_SUFFIX_RE, '').replace(/^[\s,;]+|[\s,;]+$/g, '');
  return cleaned || text;
}

export function emptyUsage(): UsageTotals {
  return {
    prompt_tokens: 0,
    cached_tokens: 0,
    completion_tokens: 0,
    reasoning_tokens: 0,
    total_tokens: 0,
    cost_usd: 0,
    requests: 0,
  };
}
