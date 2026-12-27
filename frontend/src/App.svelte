<script lang="ts">
  import { onMount } from 'svelte';
  import ChatView from './components/ChatView.svelte';
  import ConfirmDialog from './components/ConfirmDialog.svelte';
  import CorpusView from './components/CorpusView.svelte';
  import Nav from './components/Nav.svelte';
  import NewProjectDialog from './components/NewProjectDialog.svelte';
  import SessionsView from './components/SessionsView.svelte';
  import SettingsView from './components/SettingsView.svelte';
  import TopBar from './components/TopBar.svelte';
  import { bootstrap, setTab, appState } from './lib/app.svelte';

  onMount(() => {
    void bootstrap();
  });
</script>

<div class="app-shell">
  <TopBar />
  <div class="layout">
    <Nav />
    <main class="content" id="konten">
      {#if appState.error}
        <div class="banner banner-error" role="alert" style="margin-bottom: 10px;">
          <span>{appState.error}</span>
          <button class="btn btn-ghost" type="button" onclick={() => (appState.error = '')}>
            Tutup
          </button>
        </div>
      {/if}
      {#if appState.notice}
        <div class="banner banner-ok" role="status" style="margin-bottom: 10px;">
          {appState.notice}
        </div>
      {/if}
      {#if appState.health.checked && !appState.health.ok}
        <div class="banner banner-warn" role="status" style="margin-bottom: 10px;">
          <span>Backend belum terhubung: {appState.health.message}</span>
          <button class="btn" type="button" onclick={() => setTab('pengaturan')}>
            Buka Pengaturan
          </button>
        </div>
      {/if}

      {#if appState.tab === 'riset'}
        <ChatView />
      {:else if appState.tab === 'korpus'}
        <CorpusView />
      {:else if appState.tab === 'sesi'}
        <SessionsView />
      {:else}
        <SettingsView />
      {/if}
    </main>
  </div>
</div>

{#if appState.showNewProject}
  <NewProjectDialog />
{/if}
{#if appState.confirm}
  <ConfirmDialog />
{/if}
