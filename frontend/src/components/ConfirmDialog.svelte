<script lang="ts">
  import { errorMessage, appState } from '../lib/app.svelte';

  let dialog: HTMLDialogElement | undefined = $state();
  let busy = $state(false);
  let error = $state('');

  $effect(() => {
    if (!dialog) return;
    if (appState.confirm && !dialog.open) {
      error = '';
      dialog.showModal();
    } else if (!appState.confirm && dialog.open) {
      dialog.close();
    }
  });

  async function confirm() {
    const data = appState.confirm;
    if (!data || busy) return;
    busy = true;
    error = '';
    try {
      await data.action();
      appState.confirm = null;
    } catch (err) {
      error = errorMessage(err);
    } finally {
      busy = false;
    }
  }

  function cancel() {
    if (busy) return;
    appState.confirm = null;
  }
</script>

<dialog bind:this={dialog} class="dialog" aria-labelledby="confirm-title" onclose={cancel}>
  {#if appState.confirm}
    <h2 id="confirm-title">{appState.confirm.title}</h2>
    <p class="muted">{appState.confirm.message}</p>
    {#if error}
      <p class="banner banner-error" role="alert">{error}</p>
    {/if}
    <div class="dialog-actions">
      <button type="button" class="btn" onclick={cancel} disabled={busy}>Batal</button>
      <button type="button" class="btn btn-danger" onclick={confirm} disabled={busy}>
        {busy ? 'Memproses...' : appState.confirm.confirmLabel}
      </button>
    </div>
  {/if}
</dialog>
