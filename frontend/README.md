# Frontend

Web app riset dokumen panjang untuk SubQ Savant. Stack: Svelte 5 (runes), Vite 8, TypeScript 5.9, `marked` + `DOMPurify` untuk render Markdown yang aman. Tanpa framework CSS; gaya ada di `src/app.css`.

## Jalankan

Butuh Node 24 dan backend yang sudah jalan di `http://127.0.0.1:8787` (lihat [backend/README.md](../backend/README.md)).

```bash
cd frontend
npm install
npm run dev        # http://127.0.0.1:5173, /api diteruskan ke 127.0.0.1:8787
```

Build dan pratinjau:

```bash
npm run check      # svelte-check
npm run build      # hasil di dist/
npm run preview    # http://127.0.0.1:4173
```

Kalau backend pindah host atau port, ubah `server.proxy` di `vite.config.ts`. Untuk build produksi, atur URL backend di tab Pengaturan aplikasi.

## Struktur

```
src/
├─ App.svelte            # tab riset, korpus, sesi, pengaturan
├─ app.css               # token desain dan komponen dasar
├─ app.svelte.ts         # state global, aksi API, streaming chat
├─ components/           # TopBar, Nav, ChatView, MessageCard, CorpusView,
│                        # SessionsView, SettingsView, dialog
└─ lib/
   ├─ api.ts             # fetch wrapper + klien SSE
   ├─ format.ts          # angka, waktu, biaya, parser jawaban terstruktur
   ├─ markdown.ts        # marked + DOMPurify
   └─ types.ts           # tipe respons backend
```

## Perilaku

- API key SubQ diisi pengguna di tab Pengaturan, disimpan di `localStorage` (kunci `subq-research-settings-v1`), dan dikirim per request lewat header `X-SubQ-Api-Key`. Backend tidak menyimpannya.
- Data yang tersimpan di browser hanya pengaturan. Project, dokumen, sesi, dan pesan ada di database backend.
- Upload dokumen dikirim sebagai multipart ke `/api/projects/{id}/documents`. Ekstraksi PDF dilakukan di server dengan pypdf, termasuk penanda halaman.
- Jawaban terstruktur ditampilkan sebagai Markdown plus daftar klaim. Tiap klaim diberi status terverifikasi, tidak terverifikasi, atau belum diverifikasi. Nomor halaman dirapikan ke angka saja; artefak output model yang tidak berbentuk nomor halaman dibuang.
- Streaming chat memakai SSE dari `/api/sessions/{id}/chat`, lalu event `meta` mengisi sitasi dan pemakaian token.

## Gaya tampilan

Arah desain dari pengguna: glassmorphism, pastel lembut, sudut membulat, latar putih. Efek kaca hanya dipakai di topbar dan kotak tulis pesan. Token warna, radius, dan fokus ada di bagian atas `src/app.css`.

Aturan kerja ada di [AGENTS.md](../AGENTS.md); untuk perubahan UI baca juga `.agents/skills/antislop/SKILL.md` dan `.agents/skills/antislop-ui/SKILL.md`.
