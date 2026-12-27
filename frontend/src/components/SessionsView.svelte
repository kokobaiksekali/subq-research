<script lang="ts">
  import {
    activeProject,
    createSession,
    errorMessage,
    requestDeleteSession,
    selectSession,
    setTab,
    appState,
  } from '../lib/app.svelte';
  import { formatDateTime, formatNumber, formatUsd } from '../lib/format';

  const project = $derived(activeProject());

  let title = $state('');
  let creating = $state(false);
  let createError = $state('');

  async function onCreate(event: SubmitEvent) {
    event.preventDefault();
    createError = '';
    creating = true;
    try {
      await createSession(title);
      title = '';
    } catch (err) {
      createError = errorMessage(err);
    } finally {
      creating = false;
    }
  }

  async function open(sessionId: string) {
    await selectSession(sessionId);
    setTab('riset');
  }
</script>

<section class="stack" aria-labelledby="sessions-heading">
  <h2 id="sessions-heading" class="section-title">Sesi riset</h2>

  {#if !project}
    <div class="empty">
      <h2>Belum ada proyek</h2>
      <p class="muted">Buat proyek dulu sebelum membuat sesi.</p>
      <button class="btn btn-primary" type="button" onclick={() => (appState.showNewProject = true)}>
        Buat proyek
      </button>
    </div>
  {:else}
    <form class="card stack" onsubmit={onCreate}>
      <div class="field">
        <label for="session-title">Judul sesi</label>
        <input
          id="session-title"
          type="text"
          bind:value={title}
          placeholder="Misalnya: Ringkasan paper A dan B"
        />
      </div>
      {#if createError}
        <p class="banner banner-error" role="alert">{createError}</p>
      {/if}
      <div class="row">
        <button class="btn btn-primary" type="submit" disabled={creating}>
          {creating ? 'Membuat...' : 'Buat sesi'}
        </button>
      </div>
    </form>

    {#if appState.loading.sessions}
      <p class="muted">Memuat sesi...</p>
    {:else if appState.sessions.length === 0}
      <div class="empty">
        <h2>Belum ada sesi</h2>
        <p class="muted">
          Buat sesi untuk menyimpan riwayat tanya-jawab. Setiap sesi memakai prefix korpus yang
          sama sehingga cache prompt bisa terpakai.
        </p>
      </div>
    {:else}
      <ul class="session-list list-reset">
        {#each appState.sessions as session (session.id)}
          <li class="session-item">
            <div class="doc-main">
              <span class="session-title">{session.title || 'Tanpa judul'}</span>
              <span class="doc-meta">
                {session.messages ?? 0} pesan · {formatNumber(session.usage?.total_tokens ?? 0)}{' '}
                token · {formatUsd(session.usage?.cost_usd ?? 0)} · {formatDateTime(
                  session.created_at,
                )}
              </span>
            </div>
            <div class="row">
              {#if appState.activeSessionId === session.id}
                <span class="chip chip-ok">Aktif</span>
              {/if}
              <button class="btn" type="button" onclick={() => void open(session.id)}>Buka</button>
              <button
                class="btn btn-danger"
                type="button"
                onclick={() => void requestDeleteSession(session)}
              >
                Hapus
              </button>
            </div>
          </li>
        {/each}
      </ul>
    {/if}
  {/if}
</section>
