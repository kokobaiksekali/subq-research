<script lang="ts">
  import {
    activeProject,
    checkHealth,
    errorMessage,
    flashNotice,
    loadModels,
    persistSettings,
    requestDeleteProject,
    saveProject,
    appState,
  } from '../lib/app.svelte';
  import type { Effort } from '../lib/types';

  const project = $derived(activeProject());

  let testing = $state(false);
  let savingProject = $state(false);
  let projectError = $state('');

  let projectName = $state('');
  let projectPrompt = $state('');
  let projectModel = $state('');
  let projectEffort = $state<Effort>('high');

  $effect(() => {
    const p = project;
    if (!p) return;
    projectName = p.name;
    projectPrompt = p.system_prompt;
    projectModel = p.model;
    projectEffort = p.reasoning_effort;
  });

  async function testConnection() {
    testing = true;
    persistSettings();
    try {
      const ok = await checkHealth();
      if (ok) await loadModels();
      else flashNotice('Koneksi ke backend gagal.');
    } finally {
      testing = false;
    }
  }

  function saveConnection(event: SubmitEvent) {
    event.preventDefault();
    persistSettings();
    flashNotice('Pengaturan koneksi disimpan.');
  }

  async function onSaveProject(event: SubmitEvent) {
    event.preventDefault();
    projectError = '';
    if (!projectName.trim()) {
      projectError = 'Nama proyek wajib diisi.';
      return;
    }
    savingProject = true;
    try {
      await saveProject({
        name: projectName,
        system_prompt: projectPrompt,
        model: projectModel,
        reasoning_effort: projectEffort,
      });
    } catch (err) {
      projectError = errorMessage(err);
    } finally {
      savingProject = false;
    }
  }
</script>

<section class="stack" aria-labelledby="settings-heading">
  <h2 id="settings-heading" class="section-title">Pengaturan</h2>

  <form class="card stack" onsubmit={saveConnection}>
    <h3 class="section-title">Koneksi backend</h3>
    <div class="field">
      <label for="backend-url">URL backend</label>
      <input
        id="backend-url"
        type="url"
        bind:value={appState.settings.backendUrl}
        placeholder="http://127.0.0.1:8787"
        autocomplete="off"
      />
    </div>
    <div class="field">
      <label for="api-key">API key SubQ</label>
      <input
        id="api-key"
        type="password"
        bind:value={appState.settings.apiKey}
        placeholder="sk-proj-..."
        autocomplete="off"
      />
      <span class="muted small">
        Dikirim per request lewat header X-SubQ-Api-Key. Backend tidak menyimpannya.
      </span>
    </div>

    {#if appState.health.checked}
      <p
        class={['banner', appState.health.ok ? 'banner-ok' : 'banner-error']}
        role="status"
      >
        {appState.health.message}
      </p>
    {/if}

    <div class="row">
      <button class="btn" type="button" onclick={testConnection} disabled={testing}>
        {testing ? 'Menguji...' : 'Tes koneksi'}
      </button>
      <button class="btn btn-primary" type="submit">Simpan pengaturan</button>
    </div>
  </form>

  {#if project}
    <form class="card stack" onsubmit={onSaveProject}>
      <h3 class="section-title">Proyek: {project.name}</h3>
      <div class="field">
        <label for="project-name">Nama proyek</label>
        <input id="project-name" type="text" bind:value={projectName} />
      </div>
      <div class="field">
        <label for="project-prompt">System prompt riset</label>
        <textarea id="project-prompt" rows="8" bind:value={projectPrompt}></textarea>
      </div>
      <div class="field">
        <label for="project-model">Model</label>
        <input
          id="project-model"
          type="text"
          list="model-options"
          bind:value={projectModel}
          placeholder="subq-savant-1.4"
        />
        <datalist id="model-options">
          {#each appState.models as model (model.id)}
            <option value={model.id}>{model.name || model.id}</option>
          {/each}
        </datalist>
      </div>
      <div class="field">
        <label for="project-effort">Reasoning effort default</label>
        <select id="project-effort" bind:value={projectEffort}>
          <option value="low">low</option>
          <option value="high">high</option>
          <option value="max">max</option>
        </select>
      </div>

      {#if projectError}
        <p class="banner banner-error" role="alert">{projectError}</p>
      {/if}

      <div class="row">
        <button class="btn btn-primary" type="submit" disabled={savingProject}>
          {savingProject ? 'Menyimpan...' : 'Simpan proyek'}
        </button>
        <button
          class="btn btn-danger"
          type="button"
          onclick={() => void requestDeleteProject()}
        >
          Hapus proyek
        </button>
      </div>
    </form>
  {:else}
    <div class="empty">
      <h2>Belum ada proyek aktif</h2>
      <p class="muted">
        Buat proyek untuk menyimpan system prompt riset, korpus, dan sesi.
      </p>
      <button class="btn btn-primary" type="button" onclick={() => (appState.showNewProject = true)}>
        Buat proyek
      </button>
    </div>
  {/if}

  <div class="banner banner-info" role="note">
    Biaya dihitung dari usage API SubQ: input $0,05/1M token, cached input $0,005/1M token, output
    $0,25/1M token. Reasoning token dibayar sebagai output.
  </div>
</section>
