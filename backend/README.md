# SubQ Research Backend

Backend API (FastAPI + SQLite) untuk aplikasi riset berbasis SubQ Savant, model dengan context window 4 juta token. Backend ini dipakai oleh web app, PWA, atau Android app di fase berikutnya.

Lokasi development saat ini: `/home/boxd/subq-research/backend` di server boxd deep-reef.

## Prinsip desain

- API key SubQ tidak disimpan dan tidak di-log. Urutan pembacaan: header `X-SubQ-Api-Key`, lalu `Authorization: Bearer ...`, lalu env `SUBQ_API_KEY`. Key tidak ditulis ke database, response, atau log.
- Prefix korpus stabil: system prompt dan seluruh dokumen disusun deterministik (`created_at ASC, id ASC`) dalam satu system message, lalu dikirim dengan `prompt_cache_key = session_id` supaya prompt cache SubQ kena. Cached input dihargai 10 kali lebih murah daripada input biasa.
- Reasoning assistant dikirim balik apa adanya. SubQ mengembalikan string reasoning terenkripsi (`rt1...`) yang harus ada di turn berikutnya; backend menyimpannya di kolom `messages.reasoning`.
- Parameter SubQ yang dipakai: `temperature` tidak dikirim (SubQ selalu 1), `reasoning_effort` hanya `low`, `high`, atau `max`, `max_tokens` (bukan `max_completion_tokens`), dan `stream_options.include_usage = true` saat streaming.
- Verifikasi kutipan: untuk output JSON terstruktur, setiap `claims[].quote` dicek substring-nya terhadap korpus (case/whitespace-insensitive, elipsis `...` didukung). Nilai `page` dirapikan ke nomor/rentang halaman saja dan akhiran `halaman N` di `source` dibuang, supaya artefak output model tidak ikut tersimpan.
- Biaya dihitung dari `usage` dengan harga SubQ Savant: input $0,05 per 1 juta token, cached input $0,005 per 1 juta token, output $0,25 per 1 juta token.
- Kalau `frontend/dist` ada, backend menyajikan file statis itu di `/` (mount paling akhir, setelah semua route `/api`). Path bisa diubah lewat env `SUBQ_RESEARCH_FRONTEND_DIST`.

## Struktur

```
backend/
├─ app/
│  ├─ main.py        # FastAPI app dan semua endpoint
│  ├─ config.py      # env, harga, timeout, lokasi DB
│  ├─ db.py          # skema SQLite dan helper
│  ├─ corpus.py      # format dokumen, prefix korpus, system message
│  ├─ subq.py        # klien SubQ (models, chat non-stream, error mapping)
│  ├─ citations.py   # ekstraksi dan verifikasi kutipan
│  ├─ cost.py        # hitung token dan biaya
│  ├─ pdf.py         # ekstraksi PDF (pypdf) dengan penanda halaman
│  └─ schemas.py     # Pydantic request models
├─ tests/            # 35 unit/integration test (tanpa network)
├─ data/             # research.db (SQLite, WAL)
├─ .env              # API key lokal (chmod 600, tidak masuk git)
├─ .env.example
├─ requirements.txt
├─ run.sh
└─ server.log
```

## Menjalankan

```bash
cd /home/boxd/subq-research/backend
./run.sh 127.0.0.1 8787        # default 127.0.0.1:8000, tapi port 8000 sudah dipakai service lain di deep-reef
# atau:
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8787
```

Backend saat ini berjalan di `http://127.0.0.1:8787` dan hanya bind ke localhost.

Cek health:

```bash
curl -s http://127.0.0.1:8787/api/health
```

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
| GET | `/api/models` | Proxy `GET /v1/models` SubQ (pakai key dari header atau env) |
| POST | `/api/projects` | Buat project `{name, system_prompt?, model?, reasoning_effort?}` |
| GET | `/api/projects` | List project + statistik korpus dan usage |
| GET | `/api/projects/{id}` | Detail project + korpus + usage |
| PATCH | `/api/projects/{id}` | Ubah name, system_prompt, model, atau reasoning_effort |
| DELETE | `/api/projects/{id}` | Hapus project (cascade) |
| POST | `/api/projects/{id}/documents` | Upload file multipart (PDF/TXT/MD/CSV/JSON) |
| POST | `/api/projects/{id}/documents/text` | Tambah dokumen dari JSON `{filename, text}` |
| GET | `/api/projects/{id}/documents` | List dokumen (tanpa teks) + total token estimasi |
| GET | `/api/projects/{id}/documents/{doc_id}?include_text=true` | Detail dokumen |
| DELETE | `/api/projects/{id}/documents/{doc_id}` | Hapus dokumen |
| GET | `/api/projects/{id}/corpus?include_text=true` | Prefix korpus yang akan dikirim ke model |
| POST | `/api/projects/{id}/sessions` | Buat sesi (`prompt_cache_key` = id sesi) |
| GET | `/api/projects/{id}/sessions` | List sesi + usage |
| GET | `/api/projects/{id}/usage` | Total token dan biaya project |
| GET | `/api/sessions/{id}` | Detail sesi + usage |
| GET | `/api/sessions/{id}/messages` | Riwayat pesan + sitasi terverifikasi |
| GET | `/api/sessions/{id}/usage` | Total token dan biaya sesi |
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

- `stream=true` (default): response `text/event-stream`. Chunk asli SubQ diteruskan apa adanya (`data: {...}`), lalu sebelum `[DONE]` ditambahkan:
  ```
  event: meta
  data: {"message_id": "...", "usage": {...}, "citations": [...], "model": "..."}
  data: [DONE]
  ```
  Kalau upstream menolak, response berisi `event: error` dengan `{"status": 400, "message": "SubQ API error ..."}` tanpa API key.
- `stream=false`: response JSON `{"message": {...}, "citations": [...], "usage": {...}}`.
- `structured=true`: mengirim `response_format` JSON Schema dengan bentuk `answer`, `claims[{claim, quote, source, page}]`, `insufficient_evidence`, dan `open_questions`. Backend otomatis memverifikasi setiap `quote` ke teks korpus.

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

## Catatan perilaku SubQ yang diterapkan

- Prefix berisi `system_prompt` dan blok `# KORPUS DOKUMEN` dengan format `<document id="..." filename="..." pages="...">...</document>`.
- `prompt_cache_key` diisi id sesi. Prefix tidak boleh berubah selama sesi; menambah atau menghapus dokumen di tengah sesi akan membatalkan cache.
- History dikirim setelah prefix dengan urutan `user`, `assistant` (termasuk field `reasoning` terenkripsi), lalu pertanyaan baru.
- `metadata` berisi `project_id` dan `session_id`.
- `stream_options: {"include_usage": true}` membuat chunk terakhir berisi `usage`.
- Usage yang dicatat: `prompt_tokens`, `prompt_tokens_details.cached_tokens`, `completion_tokens`, `completion_tokens_details.reasoning_tokens`, dan `total_tokens`.
- Format error SubQ (`{"error": {"message", "type", "code"}}`) dipetakan ke pesan `SubQ API error <status>: <message> | <code> | <type>`; status upstream diteruskan.
- Retensi data di sisi SubQ: Chat Completions dan Decisions dihapus maksimal 60 hari; Responses conversations dan file Files API tetap sampai dihapus. Database lokal ada di `data/research.db`.

## Test

```bash
cd /home/boxd/subq-research/backend
.venv/bin/python -m pytest -q
# 35 passed
```

Test mencakup perhitungan biaya, ekstraksi dan verifikasi kutipan, penyusunan prefix korpus, ekstraksi teks PDF (termasuk PDF kosong dan byte invalid), API project/dokumen/sesi, chat non-stream dengan sitasi, streaming passthrough (dengan mock transport), dan error upstream tanpa membocorkan API key.

## Hasil smoke test live (27 Des 2026, API asli)

| Uji | Hasil |
|---|---|
| `GET /api/models` | 200; daftar model termasuk `subq-savant-1.4` dan `subq-savant-1.5` |
| Chat non-stream terstruktur (1 dokumen uji, reasoning low) | 200 dalam 1,47 detik; `prompt=398`, `cached=0`, `completion=321`, `reasoning=109`; biaya `$0.00010015` |
| Chat streaming terstruktur setelahnya | SSE diteruskan, ada `event: meta` dan `[DONE]`; `prompt=785`, `cached=640`, `completion=433`, `reasoning=98`; biaya `$0.0001187`; 4 dari 4 kutipan terverifikasi |
| Total sesi | 2 request, 1.937 token, biaya `$0.00021885` |
| `GET /api/sessions/{id}/export` | Markdown lengkap dengan tabel sitasi |
| Key palsu `sk-proj-BOGUSKEY` | HTTP 401 dengan pesan `SubQ API error 401: Invalid or unknown API key \| invalid_api_key \| authentication_error`; key tidak muncul di response atau log |
| `grep sk-proj server.log` | 0 baris |

Catatan: pada turn pertama, model mengembalikan `claims: []` walaupun jawabannya memuat angka. Harness atau UI perlu menandai jawaban yang punya angka tanpa klaim sebagai belum terverifikasi.

## Batasan dan yang belum dibuat

- Belum ada autentikasi klien. Karena itu server hanya bind `127.0.0.1`. Sebelum dibuka ke luar (tunnel atau LAN), tambahkan token auth sendiri atau reverse proxy dengan auth. API key SubQ tetap tidak disimpan di server ini.
- Belum ada endpoint batch, queue, atau scheduling.
- Belum ada integrasi Responses API (stateful dan built-in `web_search_preview`); saat ini memakai Chat Completions.
- PDF hasil scan tanpa layer teks belum didukung (butuh OCR atau SubQ Files API).
- Tidak ada rate limiting atau multi-user.
- Frontend belum dibuat.

## Langkah berikutnya

1. Frontend PWA yang memakai API ini: upload korpus, pilih project, chat streaming, dan panel sitasi.
2. Tunnel (misalnya Cloudflare) plus auth token kalau backend mau diakses dari HP.
