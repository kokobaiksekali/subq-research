<script lang="ts">
  import type { Citation, Claim, Message } from '../lib/types';
  import { cleanPage, cleanSource, formatNumber, formatUsd, parseStructuredAnswer } from '../lib/format';
  import { renderMarkdown } from '../lib/markdown';

  let { message }: { message: Message } = $props();

  type ClaimRow = Claim & {
    verified: boolean | null;
    reason?: string;
  };

  const isPending = $derived(
    message.role === 'assistant' &&
      message.content === '' &&
      message.id.startsWith('local-assistant-'),
  );

  const structured = $derived(
    message.role === 'assistant' ? parseStructuredAnswer(message.content) : null,
  );

  const claimRows = $derived.by<ClaimRow[]>(() => {
    const citations: Citation[] = message.citations ?? [];
    if (citations.length > 0) {
      return citations.map((c) => ({
        claim: c.claim,
        quote: c.quote,
        source: cleanSource(c.source),
        page: cleanPage(c.page),
        verified: c.verified,
        reason: c.reason,
      }));
    }
    if (structured) {
      return structured.claims.map((c) => ({
        ...c,
        source: cleanSource(c.source),
        page: cleanPage(c.page),
        verified: null,
      }));
    }
    return [];
  });

  const hasUsage = $derived(
    message.role === 'assistant' && message.total_tokens > 0,
  );
</script>

<article class={['msg', message.role === 'user' ? 'msg-user' : 'msg-assistant']}>
  <div class="msg-role">{message.role === 'user' ? 'Kamu' : 'Savant'}</div>

  {#if message.role === 'user'}
    <div class="msg-text">{message.content}</div>
  {:else if isPending}
    <p class="muted">Sedang menulis jawaban...</p>
  {:else if structured}
    <div class="prose">{@html renderMarkdown(structured.answer)}</div>
    {#if structured.insufficient_evidence}
      <p class="banner banner-warn" role="status">
        Bukti di korpus belum cukup untuk menjawab sebagian atau seluruh pertanyaan.
      </p>
    {/if}
    {#if claimRows.length > 0}
      <ul class="claim-list list-reset">
        {#each claimRows as row, index (index)}
          <li class="claim">
            <div class="claim-head">
              <span class="claim-claim">{row.claim}</span>
              {#if row.verified === true}
                <span class="chip chip-ok">Kutipan terverifikasi</span>
              {:else if row.verified === false}
                <span class="chip chip-bad">Tidak terverifikasi</span>
              {:else}
                <span class="chip chip-neutral">Belum diverifikasi</span>
              {/if}
            </div>
            <div class="claim-meta">
              <div class="claim-quote">“{row.quote}”</div>
              <div>Sumber: {row.source}{row.page ? `, halaman ${row.page}` : ''}</div>
              {#if row.verified === false && row.reason}
                <div>Alasan: {row.reason}</div>
              {/if}
            </div>
          </li>
        {/each}
      </ul>
    {/if}
    {#if structured.open_questions.length > 0}
      <div class="stack" style="margin-top: 10px;">
        <div class="label">Pertanyaan terbuka</div>
        <ul class="small">
          {#each structured.open_questions as q (q)}
            <li>{q}</li>
          {/each}
        </ul>
      </div>
    {/if}
  {:else}
    <div class="prose">{@html renderMarkdown(message.content)}</div>
    {#if claimRows.length > 0}
      <ul class="claim-list list-reset">
        {#each claimRows as row, index (index)}
          <li class="claim">
            <div class="claim-head">
              <span class="claim-claim">{row.claim}</span>
              {#if row.verified === true}
                <span class="chip chip-ok">Kutipan terverifikasi</span>
              {:else if row.verified === false}
                <span class="chip chip-bad">Tidak terverifikasi</span>
              {:else}
                <span class="chip chip-neutral">Belum diverifikasi</span>
              {/if}
            </div>
            <div class="claim-meta">
              <div class="claim-quote">“{row.quote}”</div>
              <div>Sumber: {row.source}{row.page ? `, halaman ${row.page}` : ''}</div>
            </div>
          </li>
        {/each}
      </ul>
    {/if}
  {/if}

  {#if hasUsage}
    <div class="usage-line">
      Masuk {formatNumber(message.prompt_tokens)} ({formatNumber(message.cached_tokens)} cached) ·
      Keluar {formatNumber(message.completion_tokens)} ·
      Reasoning {formatNumber(message.reasoning_tokens)} ·
      Biaya {formatUsd(message.cost_usd)}
    </div>
  {/if}
</article>
