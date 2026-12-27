<script lang="ts">
  import { tick } from 'svelte';
  import {
    activeProject,
    createSession,
    exportCurrentSession,
    sendMessage,
    appState,
    stopStreaming,
  } from '../lib/app.svelte';
  import { formatNumber, formatUsd } from '../lib/format';
  import type { Effort } from '../lib/types';
  import MessageCard from './MessageCard.svelte';

  let question = $state('');
  let effort = $state<Effort>('high');
  let structured = $state(true);
  let endMarker: HTMLDivElement | undefined = $state();

  const project = $derived(activeProject());
  const session = $derived(appState.sessions.find((s) => s.id === appState.activeSessionId));

  $effect(() => {
    if (project) effort = project.reasoning_effort;
  });

  $effect(() => {
    const count = appState.messages.length;
    const streamed = appState.streaming.content.length;
    if (count === 0 && streamed === 0) return;
    void tick().then(() => endMarker?.scrollIntoView({ block: 'end' }));
  });

  async function onSubmit(event: SubmitEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text || appState.streaming.active) return;
    question = '';
    await sendMessage(text, { structured, reasoningEffort: effort });
  }

  async function startSession() {
    try {
      await createSession('Sesi baru');
    } catch (err) {
      appState.error = String(err);
    }
  }
</script>

<section class="chat-view" aria-labelledby="chat-heading">
  {#if !project}
    <div class="empty">
      <h2 id="chat-heading">Belum ada proyek</h2>
      <p class="muted">
        Buat proyek riset untuk menambahkan korpus dan mulai bertanya.
      </p>
      <button class="btn btn-primary" type="button" onclick={() => (appState.showNewProject = true)}>
        Buat proyek
      </button>
    </div>
  {:else if !appState.activeSessionId}
    <div class="empty">
      <h2 id="chat-heading">Belum ada sesi</h2>
      <p class="muted">
        Sesi menyimpan riwayat tanya-jawab untuk proyek "{project.name}".
      </p>
      <button class="btn btn-primary" type="button" onclick={startSession}>
        Mulai sesi
      </button>
    </div>
  {:else}
    <div class="chat-head">
      <div>
        <h2 id="chat-heading">{session?.title || 'Sesi riset'}</h2>
        <p class="muted small">
          {project.name} · {formatNumber(appState.usage.total_tokens)} token ·
          {formatUsd(appState.usage.cost_usd)}
        </p>
      </div>
      <div class="row">
        <button class="btn" type="button" onclick={() => void exportCurrentSession()}>
          Ekspor Markdown
        </button>
      </div>
    </div>

    {#if appState.streaming.error}
      <p class="banner banner-error" role="alert">{appState.streaming.error}</p>
    {/if}

    <div class="message-list">
      {#if appState.loading.messages && appState.messages.length === 0}
        <p class="muted">Memuat riwayat pesan...</p>
      {:else if appState.messages.length === 0}
        <p class="muted">
          Belum ada pertanyaan di sesi ini. Tulis pertanyaan pertama di bawah.
        </p>
      {/if}
      {#each appState.messages as message (message.id)}
        <MessageCard {message} />
      {/each}
      <div bind:this={endMarker}></div>
    </div>

    <div class="composer-wrap">
      <form class="glass-composer" onsubmit={onSubmit}>
        <div class="field">
          <label for="question">Pertanyaan riset</label>
          <textarea
            id="question"
            rows="2"
            bind:value={question}
            placeholder="Misalnya: Apa temuan utama dokumen ini?"
            disabled={appState.streaming.active}
          ></textarea>
        </div>
        <div class="composer-options">
          <label class="label" for="effort-select">Reasoning</label>
          <select id="effort-select" bind:value={effort} disabled={appState.streaming.active}>
            <option value="low">low</option>
            <option value="high">high</option>
            <option value="max">max</option>
          </select>
          <label class="checkbox-row" for="structured-check">
            <input
              id="structured-check"
              type="checkbox"
              bind:checked={structured}
              disabled={appState.streaming.active}
            />
            Terstruktur + verifikasi kutipan
          </label>
          <span class="grow"></span>
          {#if appState.streaming.active}
            <button type="button" class="btn btn-danger" onclick={stopStreaming}>
              Hentikan
            </button>
          {:else}
            <button type="submit" class="btn btn-primary" disabled={!question.trim()}>
              Kirim
            </button>
          {/if}
        </div>
      </form>
    </div>
  {/if}
</section>
