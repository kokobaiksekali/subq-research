<script lang="ts">
  import { setTab, appState } from '../lib/app.svelte';

  const tabs = [
    { id: 'riset', label: 'Riset' },
    { id: 'korpus', label: 'Korpus' },
    { id: 'sesi', label: 'Sesi' },
    { id: 'pengaturan', label: 'Pengaturan' },
  ] as const;
</script>

<nav class="nav" aria-label="Navigasi utama">
  {#each tabs as tab (tab.id)}
    <button
      type="button"
      class={['nav-item', appState.tab === tab.id ? 'active' : '']}
      aria-current={appState.tab === tab.id ? 'page' : undefined}
      onclick={() => setTab(tab.id)}
    >
      {tab.label}
    </button>
  {/each}
</nav>
