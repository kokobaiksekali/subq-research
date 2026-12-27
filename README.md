# SubQ Research

Aplikasi riset untuk dokumen panjang berbasis [SubQ Savant](https://subq.ai), model Subquadratic dengan context window 4 juta token. Repo ini berisi backend API dan frontend web app.

Repo: https://github.com/kokobaiksekali/subq-research

## Struktur

| Path | Isi |
|---|---|
| `backend/` | API FastAPI + SQLite untuk project, korpus dokumen, sesi riset, chat streaming, verifikasi kutipan, dan penghitungan biaya |
| `frontend/` | Web app Svelte 5 + Vite: chat streaming, korpus dokumen, sesi, pengaturan, ekspor Markdown. Detail di [frontend/README.md](frontend/README.md) |
| `.agents/skills/` | Skill anti-slop v4.1.9 dari [miqdadbadjuber/anti-slop](https://github.com/miqdadbadjuber/anti-slop) (MIT) dan Ponytail 5.4.0 dari [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) (MIT) |
| `AGENTS.md` | Konvensi repo dan pointer skill untuk AI coding agent |

## Menjalankan backend

Butuh Python 3.12 dan API key SubQ. Key bisa dikirim per request lewat header `X-SubQ-Api-Key`, atau disimpan sebagai `SUBQ_API_KEY` di `backend/.env` (file ini tidak masuk git).

```bash
cd backend
./run.sh 127.0.0.1 8787
```

Server berjalan di `http://127.0.0.1:8787`. Port 8000 di deep-reef sudah dipakai service lain.

Test backend:

```bash
cd backend
.venv/bin/python -m pytest -q
```

Daftar endpoint, bentuk body request, contoh `curl`, dan catatan perilaku SubQ ada di [backend/README.md](backend/README.md).

## Menjalankan frontend

Butuh Node 24. Jalankan backend lebih dulu.

```bash
cd frontend
npm install
npm run dev        # http://127.0.0.1:5173, /api diteruskan ke 127.0.0.1:8787
```

Build produksi: `npm run build`, lalu `npm run preview` untuk pratinjau di `http://127.0.0.1:4173`. API key SubQ diisi di tab Pengaturan aplikasi.

Setelah `npm run build`, backend menyajikan `frontend/dist` di `/`, jadi satu origin sudah cukup untuk app dan API.

## Publish di boxd

Mesin deep-reef memakai proxy boxd untuk port 8787:

```bash
boxd machine proxy new subq --port 8787     # https://subq.deep-reef.boxd.sh
boxd machine proxy set-auth subq --auth on  # opsional: wajib sign-in boxd
```

Backend harus bind ke `0.0.0.0` supaya proxy bisa menjangkaunya: `./run.sh 0.0.0.0 8787`.

## Biaya dan penyimpanan data

Biaya dihitung dari `usage` API SubQ Savant: input $0,05 per 1 juta token, cached input $0,005 per 1 juta token, output $0,25 per 1 juta token. Reasoning token dibayar sebagai output.

Korpus dan hasil percakapan disimpan di SQLite lokal `backend/data/research.db`. API key SubQ tidak disimpan dan tidak ditulis ke log.

## Skill untuk agent

Repo membawa dua kumpulan skill di `.agents/skills/`:

- anti-slop v4.1.9: aturan untuk UI, web, copy, komentar kode, dan pixel clone.
- Ponytail 5.4.0: aturan lazy senior dev, yaitu perubahan terkecil yang utuh tanpa memotong validasi, error handling, keamanan, aksesibilitas, atau test.

Pointer kedua skill ada di `AGENTS.md`.
