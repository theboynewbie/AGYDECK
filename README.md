# AgyDeck

Personal AI Web Dashboard bertenaga **model AgyDeck** yang dirancang ringan untuk server Linux (sangat nyaman di spesifikasi 4 core / 4 GB RAM).

Antarmuka menggunakan kombinasi tipografi **Plus Jakarta Sans** (display, navigasi, metrik) dan **Inter** (teks percakapan & formulir), lengkap dengan tema gelap & terang, streaming real-time via SSE, penyimpanan riwayat sesi di SQLite, serta panel telemetri host Linux.

## Fitur Utama

- **Chat Console Real-Time (SSE):** Interaksi langsung dengan model AgyDeck secara streaming (teks, proses berpikir, aktivitas tool) dan tombol **Hentikan** saat generasi berjalan.
- **Manajemen Sesi di SQLite:** Buat sesi baru, cari sesi (`Ctrl+K`), ubah nama, hapus, dan ekspor percakapan ke Markdown (`.md`).
- **Server & Runtime Telemetry:** Menampilkan data nyata dari host (CPU, RAM, Disk, OS, Python, status AgyDeck Engine), total token tercatat, serta tombol **Uji Koneksi Engine**.
- **Pengaturan Model:** Atur default model AgyDeck, reasoning effort, direktori workspace, batas waktu, dan mode sandbox.
- **Proteksi & Role-Based Access Control (Admin vs User):**
  - Panel **Masuk & Daftar** (Email/Password + **Lanjutkan dengan Google** via OAuth 2.0).
  - Semua pendaftaran baru otomatis mendapatkan role **User** (hanya dapat menggunakan Chat AI dan riwayat sesinya sendiri).
  - Role **Admin** memiliki akses penuh ke seluruh fitur: Chat Console, Server & Runtime, Pengaturan Model, toggle Sandbox, serta menu **Kelola Pengguna** (ubah role & aktif/nonaktifkan akun).
- **Demo Mode:** Set `AGYDECK_DEMO_MODE=true` di `.env` jika ingin menguji antarmuka tanpa engine terpasang.

## Konfigurasi Akun Admin & Google Login

1. **Akun Admin Awal:** Diisi melalui `.env` (`AGYDECK_ADMIN_EMAIL` dan `AGYDECK_ADMIN_PASSWORD`, default `admin@agydeck.local` / `admin12345` — segera ubah sebelum dipakai di server).
2. **Aktifkan Daftar / Masuk dengan Google (Opsional):**
   - Buat OAuth 2.0 Client ID (Web Application) di Google Cloud Console.
   - Tambahkan **Authorized Redirect URI**: `<AGYDECK_PUBLIC_URL>/api/auth/google/callback` (contoh lokal: `http://127.0.0.1:8420/api/auth/google/callback`).
   - Isi `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, dan `AGYDECK_PUBLIC_URL` di file `.env`, lalu restart AgyDeck.

## Cara Menjalankan di Linux Server

### 1. Siapkan AgyDeck Engine
Pastikan binary engine (`agy`) sudah terpasang dan terautentikasi di server Anda, lalu verifikasi:

```bash
agy --version
```

### 2. Clone & Install Dependensi

```bash
git clone https://github.com/theboynewbie/AGYDECK.git
cd AGYDECK

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
```

Edit `.env` sesuai kebutuhan (sangat disarankan mengisi `AGYDECK_ACCESS_TOKEN` jika akan diakses lewat jaringan).

### 3. Jalankan Secara Lokal

```bash
python run.py
```

Buka `http://127.0.0.1:8420` di browser.

### 4. Jalankan 24/7 dengan `systemd`

1. Sesuaikan path dan user di [deploy/agydeck.service](deploy/agydeck.service).
2. Pasang sebagai service:
   ```bash
   sudo cp deploy/agydeck.service /etc/systemd/system/agydeck.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now agydeck
   sudo systemctl status agydeck
   ```

### 5. Akses Jarak Jauh yang Aman
- **Tailscale / WireGuard (Direkomendasikan):** Biarkan `AGYDECK_HOST=127.0.0.1` atau bind ke IP Tailscale server Anda tanpa membuka port ke internet publik.
- **Caddy HTTPS:** Jika memakai domain sendiri, gunakan contoh [deploy/Caddyfile.example](deploy/Caddyfile.example) (`flush_interval -1` penting agar streaming SSE langsung tampil tanpa buffering) dan pastikan `AGYDECK_ACCESS_TOKEN` diaktifkan.

## Struktur Proyek

```text
AGYDECK/
├── backend/
│   ├── agy_runner.py   # Streaming runner & parser NDJSON untuk AgyDeck Engine
│   ├── config.py       # Konfigurasi environment (.env)
│   ├── database.py     # Penyimpanan sesi, pesan, dan statistik SQLite
│   └── main.py         # FastAPI endpoints & SSE streaming
├── frontend/
│   ├── css/styles.css  # Desain dashboard (Plus Jakarta Sans + Inter, Dark/Light)
│   ├── js/app.js       # Logika UI, SSE streaming, Markdown, telemetri
│   └── index.html      # Halaman utama dashboard
├── deploy/
│   ├── agydeck.service
│   └── Caddyfile.example
├── .env.example
├── requirements.txt
└── run.py
```
