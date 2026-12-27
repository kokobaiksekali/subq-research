<script lang="ts">
  import {
    DEFAULT_SYSTEM_PROMPT,
    createProject,
    errorMessage,
    appState,
  } from '../lib/app.svelte';

  let name = $state('');
  let systemPrompt = $state(DEFAULT_SYSTEM_PROMPT);
  let submitting = $state(false);
  let error = $state('');
  let dialog: HTMLDialogElement | undefined = $state();

  $effect(() => {
    if (!dialog) return;
    if (appState.showNewProject && !dialog.open) {
      dialog.showModal();
    } else if (!appState.showNewProject && dialog.open) {
      dialog.close();
    }
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    error = '';
    if (!name.trim()) {
      error = 'Nama proyek wajib diisi.';
      return;
    }
    submitting = true;
    try {
      await createProject(name, systemPrompt);
      name = '';
      systemPrompt = DEFAULT_SYSTEM_PROMPT;
      appState.showNewProject = false;
    } catch (err) {
      error = errorMessage(err);
    } finally {
      submitting = false;
    }
  }

  function close() {
    if (!submitting) appState.showNewProject = false;
  }
</script>

<dialog bind:this={dialog} class="dialog" aria-labelledby="new-project-title" onclose={close}>
  <h2 id="new-project-title">Proyek riset baru</h2>
  <form class="stack" onsubmit={submit}>
    <div class="field">
      <label for="new-project-name">Nama proyek</label>
      <input
        id="new-project-name"
        type="text"
        bind:value={name}
        placeholder="Misalnya: Review paper sparse attention"
        required
      />
    </div>
    <div class="field">
      <label for="new-project-prompt">System prompt riset</label>
      <textarea id="new-project-prompt" rows="6" bind:value={systemPrompt}></textarea>
    </div>
    {#if error}
      <p class="banner banner-error" role="alert">{error}</p>
    {/if}
    <div class="dialog-actions">
      <button type="button" class="btn" onclick={close} disabled={submitting}>Batal</button>
      <button type="submit" class="btn btn-primary" disabled={submitting}>
        {submitting ? 'Membuat...' : 'Buat proyek'}
      </button>
    </div>
  </form>
</dialog>
