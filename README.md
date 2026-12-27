# SubQ Research Backend

Backend API (FastAPI + SQLite) untuk aplikasi riset berbasis **SubQ Savant** (4M token context).
Dibuat untuk dipakai oleh web app / PWA / Android app di fase berikutnya.

Lokasi saat ini: `/home/boxd/subq-research/backend` (server `boxd deep-reef`).

## Prinsip desain

1. **API key SubQ tidak pernah disimpan atau di-log.** Key diambil dari header
   `X-SubQ-Api-Key` (atau `Authorization: Bearer ...`) lalu fallback ke env `SUBQ_API_KEY`.
   Key tidak pernah ditulis ke database, response, atau log.
2. **Prefix korpus stabil.** System prompt + seluruh dokumen disusun deterministik
   (`created_at ASC, id ASC`) sebagai satu system message, lalu dikirim dengan
   `prompt_cache_key = session_id` agar prompt cache SubQ kena (cached input 10x lebih murah).
3. **Reasoning assistant di-replay apa adanya.** SubQ mengembalikan string reasoning terenkripsi
   (`rt1...`) yang harus dikirim kembali pada turn berikutnya; backend menyimpannya di kolom
   `messages.reasoning` dan menyertakannya di history.
4. **Guard parameter SubQ:** `temperature` tidak pernah dikirim (SubQ selalu 1),
   `reasoning_effort` hanya `low|high|max` (bukan `none`), `max_tokens` (bukan
   `max_completion_tokens`), `stream_options.include_usage = true` untuk streaming.
5. **Verifikasi kutipan.** Bila output berupa JSON terstruktur, setiap `claims[].quote`
   dicek substring-nya (case/whitespace-insensitive, support elipsis `...`) terhadap korpus.
6. **Biaya dihitung sendiri** dari `usage` dengan harga resmi SubQ:
   input `$0.05`/1M, cached input `$0.005`/1M, output `$0.25`/1M.

## Struktur

```
backend/
├─ app/
│  ├─ main.py        # FastAPI app + semua endpoint
│  ├─ config.py      # env, harga, timeout, lokasi DB
│  ├─ db.py          # skema SQLite + helper
│  ├─ corpus.py      # format dokumen, prefix korpus, system message
│  ├─ subq.py        # klien SubQ (models, chat non-stream, error mapping)
│  ├─ citations.py   # ekstraksi & verifikasi kutipan
│  ├─ cost.py        # hitung token & biaya
│  ├─ pdf.py         # ekstraksi PDF (pypdf) dengan penanda halaman
│  └─ schemas.py     # Pydantic request models
├─ tests/            # 29 unit/integration test (tanpa network)
├─ data/             # research.db (SQLite, WAL)
├─ .env              # API key testing (chmod 600, JANGAN commit)
├─ .env.example
├─ requirements.txt
├─ run.sh
└─ server.log
```

## Menjalankan

```bash
cd /home/boxd/subq-research/backend
./run.sh 127.0.0.1 8787        # default 127.0.0.1:8000, tapi port 8000 sedang dipakai service lain di deep-reef
# atau:
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8787
```

Backend saat ini sedang berjalan di `http://127.0.0.1:8787` (bind localhost saja).
Cek: `curl -s http://127.0.0.1:8787/api/health`.

Konfigurasi `.env`:

```
SUBQ_API_KEY=sk-proj-...
SUBQ_BASE_URL=https://api.subq.ai/v1
SUBQ_DEFAULT_MODEL=subq-savant-1.4
SUBQ_DEFAULT_REASONING_EFFORT=high
# SUBQ_RESEARCH_DATA_DIR=/home/boxd/subq-research/backend/data
```

## Endpoint

| Method | Path | Fungsi |
|---|---|---|
| GET | `/api/health` | Status service, model default, apakah env key ada |
| GET | `/api/models` | Proxy `GET /v1/models` SubQ (pakai key dari header/env) |
| POST | `/api/projects` | Buat project `{name, system_prompt?, model?, reasoning_effort?}` |
| GET | `/api/projects` | List project + statistik korpus & usage |
| GET | `/api/projects/{id}` | Detail project + korpus + usage |
| PATCH | `/api/projects/{id}` | Ubah name/system_prompt/model/reasoning_effort |
| DELETE | `/api/projects/{id}` | Hapus project (cascade) |
| POST | `/api/projects/{id}/documents` | Upload file multipart (PDF/TXT/MD/CSV/JSON) |
| POST | `/api/projects/{id}/documents/text` | Tambah dokumen dari JSON `{filename, text}` |
| GET | `/api/projects/{id}/documents` | List dokumen (tanpa teks) + total token estimasi |
| GET | `/api/projects/{id}/documents/{doc_id}?include_text=true` | Detail dokumen |
| DELETE | `/api/projects/{id}/documents/{doc_id}` | Hapus dokumen |
| GET | `/api/projects/{id}/corpus?include_text=true` | Prefix korpus yang akan dikirim ke model |
| POST | `/api/projects/{id}/sessions` | Buat sesi (`prompt_cache_key` = id sesi) |
| GET | `/api/projects/{id}/sessions` | List sesi + usage |
| GET | `/api/projects/{id}/usage` | Total token & biaya project |
| GET | `/api/sessions/{id}` | Detail sesi + usage |
| GET | `/api/sessions/{id}/messages` | Riwayat pesan + sitasi terverifikasi |
| GET | `/api/sessions/{id}/usage` | Total token & biaya sesi |
| GET | `/api/sessions/{id}/export` | Ekspor percakapan ke Markdown |
| DELETE | `/api/sessions/{id}` | Hapus sesi |
| POST | `/api/sessions/{id}/chat` | Tanya model (SSE stream atau JSON) |

### Body `POST /api/sessions/{id}/chat`

```json
{
  "question": "Berapa skor RULER di 4M token?",
  "stream": true,
  "structured": false,
  "include_history": true,
  "reasoning_effort": "low",
  "max_tokens": null,
  "model": null
}
```

- `stream=true` (default): response `text/event-stream`. Chunk asli SubQ diteruskan apa adanya
  (`data: {...}`), lalu sebelum `[DONE]` ditambahkan:
  ```
  event: meta
  data: {"message_id": "...", "usage": {...}, "citations": [...], "model": "..."}
  data: [DONE]
  ```
  Kalau upstream menolak: `event: error` dengan
  `{"status": 400, "message": "SubQ API error ..."}` (tanpa API key).
- `stream=false`: response JSON
  `{"message": {...}, "citations": [...], "usage": {...}}`.
- `structured=true`: mengirim `response_format` JSON Schema dengan bentuk:
  `answer`, `claims[{claim, quote, source, page}]`, `insufficient_evidence`,
  `open_questions`. Backend otomatis memverifikasi setiap `quote` ke teks korpus.

### Contoh curl

```bash
BASE=http://127.0.0.1:8787

# 1. buat project
curl -s -X POST $BASE/api/projects -H 'Content-Type: application/json' \
  -d '{"name":"Riset Saya","system_prompt":"Kamu peneliti. Jawab hanya dari korpus."}'

# 2. upload dokumen teks
curl -s -X POST $BASE/api/projects/<PROJECT_ID>/documents/text \
  -H 'Content-Type: application/json' \
  -d '{"filename":"paper.md","text":"[page 1]\nIsi paper..."}'

# 3. buat sesi
curl -s -X POST $BASE/api/projects/<PROJECT_ID>/sessions \
  -H 'Content-Type: application/json' -d '{"title":"Sesi 1"}'

# 4. tanya (non-stream, terstruktur)
curl -s -X POST $BASE/api/sessions/<SESSION_ID>/chat \
  -H 'Content-Type: application/json' \
  -H 'X-SubQ-Api-Key: sk-proj-...' \
  -d '{"question":"Apa temuan utama?","stream":false,"structured":true,"reasoning_effort":"low"}'

# 5. tanya (stream SSE)
curl -N -X POST $BASE/api/sessions/<SESSION_ID>/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"Jelaskan metodologinya.","stream":true}'
```

## Catatan SubQ yang sudah diterapkan

- Prefix = system message berisi `system_prompt` + blok `# KORPUS DOKUMEN` dengan
  `<document id="..." filename="..." pages="...">...</document>`.
- `prompt_cache_key` diisi id sesi; prefix tidak boleh berubah selama sesi (menambah/menghapus
  dokumen di tengah sesi akan membatalkan cache).
- History dikirim setelah prefix: `user` → `assistant` (dengan `reasoning` terenkripsi) → dst.
- `metadata` berisi `project_id` dan `session_id`.
- `stream_options: {"include_usage": true}` -> chunk terakhir berisi `usage`.
- Usage yang dicatat: `prompt_tokens`, `prompt_tokens_details.cached_tokens`,
  `completion_tokens`, `completion_tokens_details.reasoning_tokens`, `total_tokens`.
- Format error SubQ (`{"error": {"message", "type", "code"}}`) dipetakan ke pesan
  `SubQ API error <status>: <message> | <code> | <type>`; status upstream diteruskan.
- Retensi data di sisi SubQ: Chat Completions/Decisions dihapus ≤60 hari; Responses conversations
  dan file Files API tetap sampai dihapus. DB lokal ada di `data/research.db`.

## Test

```bash
cd /home/boxd/subq-research/backend
.venv/bin/python -m pytest -q
# 29 passed
```

Test mencakup: perhitungan biaya, ekstraksi & verifikasi kutipan, penyusunan prefix korpus,
API project/dokumen/sesi, chat non-stream + sitasi, streaming passthrough (dengan mock transport),
error upstream tanpa bocor API key.

## Hasil smoke test live (27 Des 2026, API asli)

- `GET /api/models` → 200, daftar model termasuk `subq-savant-1.4`, `subq-savant-1.5`.
- Chat non-stream terstruktur dengan 1 dokumen uji → HTTP 200, 3,3 detik; 4 klaim → **4/4
  kutipan terverifikasi**; usage `prompt=398, cached=0, completion=702,
  reasoning=98`; biaya `$0.0001954`.
- Chat streaming turn berikutnya → SSE diteruskan + `event: meta` + `[DONE]`;
  `prompt=1123, cached=384` (cache hit), `completion=97, reasoning=24`; biaya `$0.00006312`.
- `GET /api/sessions/{id}/usage` → 2 request, total token 2320, biaya `$0.00025852`.
- `GET /api/sessions/{id}/export` → Markdown lengkap dengan tabel sitasi.
- Key palsu `sk-proj-BOGUSKEY` → HTTP 401
  `SubQ API error 401: Invalid or unknown API key | invalid_api_key | authentication_error`
  (key tidak muncul di response/log).
- `grep sk-proj server.log` → 0 baris.
- Project uji `prj_8b4d294da9864c78` ("Riset Uji Savant") masih ada di DB sebagai data contoh.

## Batasan / belum dibuat

- **Belum ada autentikasi** untuk klien backend. Karena itu server hanya bind `127.0.0.1`.
  Sebelum dibuka ke luar (tunnel/LAN), tambahkan API key/token sendiri atau reverse proxy
  dengan auth. API key SubQ tetap tidak disimpan di server ini.
- Belum ada endpoint batch/queue atau scheduling.
- Belum integrasi Responses API (stateful + built-in `web_search_preview`); saat ini Chat
  Completions (lihat `app/subq.py` untuk menambah).
- PDF scan tanpa layer teks belum didukung (butuh OCR atau SubQ Files API).
- Tidak ada rate limiting / multi-user.
- Frontend belum dibuat.

## Ide next step

1. Frontend web app (Vite + Svelte/React) memakai API di atas:
   upload korpus → pilih project → chat streaming → panel sitasi.
2. Tambah endpoint `POST /api/projects/{id}/documents` sudah ada; untuk frontend bisa langsung
   pakai `FormData`.
3. Kalau mau diakses dari HP: tunnel (mis. Cloudflare) + auth token.
