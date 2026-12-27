<script lang="ts">
  import {
    activeProject,
    addTextDocument,
    errorMessage,
    requestDeleteDocument,
    appState,
    uploadFile,
  } from '../lib/app.svelte';
  import { formatDateTime, formatNumber } from '../lib/format';

  const project = $derived(activeProject());

  let fileInput: HTMLInputElement | undefined = $state();
  let selectedFile: File | null = $state(null);
  let uploadError = $state('');

  let textFilename = $state('');
  let textBody = $state('');
  let textError = $state('');
  let addingText = $state(false);

  function onFileChange(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    selectedFile = input.files?.[0] ?? null;
    uploadError = '';
  }

  async function onUpload(event: SubmitEvent) {
    event.preventDefault();
    if (!selectedFile || appState.loading.upload) return;
    uploadError = '';
    try {
      await uploadFile(selectedFile);
      selectedFile = null;
      if (fileInput) fileInput.value = '';
    } catch (err) {
      uploadError = errorMessage(err);
    }
  }

  async function onAddText(event: SubmitEvent) {
    event.preventDefault();
    textError = '';
    if (!textFilename.trim()) {
      textError = 'Nama file wajib diisi.';
      return;
    }
    if (!textBody.trim()) {
      textError = 'Isi teks wajib diisi.';
      return;
    }
    addingText = true;
    try {
      await addTextDocument(textFilename, textBody);
      textFilename = '';
      textBody = '';
    } catch (err) {
      textError = errorMessage(err);
    } finally {
      addingText = false;
    }
  }
</script>

<section class="stack" aria-labelledby="corpus-heading">
  <h2 id="corpus-heading" class="section-title">Korpus proyek</h2>

  {#if !project}
    <div class="empty">
      <h2>Belum ada proyek</h2>
      <p class="muted">Buat proyek dulu sebelum menambahkan dokumen.</p>
      <button class="btn btn-primary" type="button" onclick={() => (appState.showNewProject = true)}>
        Buat proyek
      </button>
    </div>
  {:else}
    <div class="card-pastel">
      <div class="row">
        <span class="chip chip-neutral">{formatNumber(appState.corpus.documents)} dokumen</span>
        <span class="chip chip-neutral">{formatNumber(appState.corpus.chars)} karakter</span>
        <span class="chip chip-neutral">
          ~{formatNumber(appState.corpus.estimated_tokens)} token (estimasi)
        </span>
      </div>
      <p class="muted small" style="margin-top: 8px;">
        Batas konteks SubQ Savant 4 juta token. Menambah atau menghapus dokumen mengubah
        prefix korpus, sehingga cache prompt sesi lama tidak terpakai lagi.
      </p>
    </div>

    <form class="card stack" onsubmit={onUpload}>
      <h3 class="section-title">Unggah file</h3>
      <div class="field">
        <label for="file-input">File dokumen (PDF, TXT, MD, CSV, JSON)</label>
        <input
          bind:this={fileInput}
          id="file-input"
          type="file"
          accept=".pdf,.txt,.md,.csv,.json,text/plain,application/pdf"
          onchange={onFileChange}
        />
      </div>
      {#if uploadError}
        <p class="banner banner-error" role="alert">{uploadError}</p>
      {/if}
      <div class="row">
        <button
          class="btn btn-primary"
          type="submit"
          disabled={!selectedFile || appState.loading.upload}
        >
          {appState.loading.upload ? 'Mengunggah...' : 'Unggah'}
        </button>
        {#if selectedFile}
          <span class="muted small">{selectedFile.name}</span>
        {/if}
      </div>
    </form>

    <details class="card">
      <summary>Tambah teks manual</summary>
      <form class="stack" onsubmit={onAddText}>
        <div class="field">
          <label for="text-filename">Nama file</label>
          <input
            id="text-filename"
            type="text"
            bind:value={textFilename}
            placeholder="catatan-paper.md"
          />
        </div>
        <div class="field">
          <label for="text-body">Isi teks</label>
          <textarea
            id="text-body"
            rows="6"
            bind:value={textBody}
            placeholder="Tempel teks dokumen di sini..."
          ></textarea>
        </div>
        {#if textError}
          <p class="banner banner-error" role="alert">{textError}</p>
        {/if}
        <div class="row">
          <button class="btn btn-primary" type="submit" disabled={addingText}>
            {addingText ? 'Menambahkan...' : 'Tambah dokumen teks'}
          </button>
        </div>
      </form>
    </details>

    <div class="stack">
      <h3 class="section-title">Dokumen</h3>
      {#if appState.loading.documents}
        <p class="muted">Memuat dokumen...</p>
      {:else if appState.documents.length === 0}
        <div class="empty">
          <h2>Korpus masih kosong</h2>
          <p class="muted">
            Unggah file atau tambahkan teks manual. Dokumen pertama akan menjadi bagian dari
            prefix yang dikirim ke Savant di setiap pertanyaan.
          </p>
        </div>
      {:else}
        <ul class="doc-list list-reset">
          {#each appState.documents as doc (doc.id)}
            <li class="doc-item">
              <div class="doc-main">
                <span class="doc-name">{doc.filename}</span>
                <span class="doc-meta">
                  {#if doc.pages > 0}{doc.pages} halaman · {/if}{formatNumber(doc.chars)}{' '}
                  karakter · ~{formatNumber(doc.estimated_tokens)} token · {formatDateTime(
                    doc.created_at,
                  )}
                </span>
              </div>
              <button
                class="btn btn-danger"
                type="button"
                onclick={() => void requestDeleteDocument(doc)}
              >
                Hapus
              </button>
            </li>
          {/each}
        </ul>
      {/if}
    </div>
  {/if}
</section>
