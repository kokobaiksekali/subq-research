# SubQ Research

Monorepo untuk aplikasi riset berbasis **SubQ Savant** (model long-context 4M token dari [Subquadratic](https://subq.ai)).

Repo: https://github.com/kokobaiksekali/subq-research

## Struktur

```
.
├── backend/     # FastAPI + SQLite: API proyek, korpus, sesi, chat streaming, verifikasi sitasi, hitung biaya
├── frontend/    # PWA / web app (belum ada kode; lihat frontend/README.md)
├── .agents/      # Skill anti-slop v4.1.9 (git subtree manual dari miqdadbadjuber/anti-slop)
└── AGENTS.md    # Konvensi repo + pointer anti-slop
```

## Backend

Lokasi: `backend/`. Dokumentasi lengkap ada di [backend/README.md](backend/README.md).

Ringkas:

- Python 3.12 + FastAPI + SQLite (WAL).
- API key SubQ tidak disimpan dan tidak di-log: dikirim lewat header `X-SubQ-Api-Key` (fallback env `SUBQ_API_KEY`).
- Prefix korpus stabil di system message + `prompt_cache_key` per sesi untuk cache hit.
- Chat mendukung SSE streaming (`stream: true`) atau JSON (`stream: false`).
- Mode `structured: true` menghasilkan JSON terstruktur; kutipan diverifikasi otomatis ke teks korpus.
- Biaya dihitung dari `usage` dengan harga resmi SubQ: input $0,05/1M, cached $0,005/1M, output $0,25/1M.

Menjalankan:

```bash
cd backend
./run.sh 127.0.0.1 8787
```

Menjalankan test:

```bash
cd backend
.venv/bin/python -m pytest -q
```

## Frontend

Lihat [frontend/README.md](frontend/README.md). Status: belum ada kode.

## anti-slop

Repo ini membawa skill [anti-slop](https://github.com/miqdadbadjuber/anti-slop) (MIT, versi 4.1.9)
di `.agents/skills/`. Aturan lengkap ada di `.agents/skills/antislop/SKILL.md`; pointer sesi ada di
`AGENTS.md`. Skill ini berlaku untuk pekerjaan UI, web, copy, komentar kode, dan pixel clone — tidak
berlaku untuk logika backend, data, infrastruktur, atau task test-only.
