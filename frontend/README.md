# Frontend

Status: belum ada kode. Folder ini disiapkan untuk PWA / web app riset SubQ Savant.

Rencana:

- PWA mobile-first dengan Vite + TypeScript; framework UI belum diputuskan (Svelte 5 atau React 19).
- Penyimpanan lokal: Dexie / IndexedDB untuk korpus, sesi, pesan, dan sitasi; `pdfjs-dist` di Web Worker untuk ekstraksi PDF beserta penanda halaman.
- Semua panggilan API lewat backend `/api/...` (lihat [backend/README.md](../backend/README.md)).
- API key SubQ diinput pengguna di UI dan dikirim per request lewat header `X-SubQ-Api-Key`; backend tidak menyimpannya.
- Default backend saat development: `http://127.0.0.1:8787`.

Aturan yang berlaku:

- Sebelum mengerjakan UI, baca `AGENTS.md`, lalu `.agents/skills/antislop/SKILL.md` dan `.agents/skills/antislop-ui/SKILL.md`.
- `DESIGN.md` belum ada. UI yang dibuat tanpa arah desain dari pengguna harus dilabeli "draft without direction".
