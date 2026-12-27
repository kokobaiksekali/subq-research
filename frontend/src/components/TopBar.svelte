<script lang="ts">
  import { selectProject, appState } from '../lib/app.svelte';

  function onProjectChange(event: Event) {
    const value = (event.currentTarget as HTMLSelectElement).value;
    if (value) void selectProject(value);
  }
</script>

<header class="topbar glass-topbar">
  <h1 class="topbar-title">SubQ Research</h1>
  <div class="topbar-project">
    <label class="sr-only" for="project-select">Proyek aktif</label>
    <select
      id="project-select"
      value={appState.activeProjectId}
      onchange={onProjectChange}
      disabled={appState.projects.length === 0}
    >
      {#if appState.projects.length === 0}
        <option value="">Belum ada proyek</option>
      {:else}
        <option value="" disabled>Pilih proyek</option>
        {#each appState.projects as project (project.id)}
          <option value={project.id}>{project.name}</option>
        {/each}
      {/if}
    </select>
  </div>
  <div class="topbar-actions">
    <button class="btn btn-primary" type="button" onclick={() => (appState.showNewProject = true)}>
      Proyek baru
    </button>
  </div>
</header>
