# AgyDeck

Personal Web Dashboard untuk **Antigravity CLI (`agy`)** yang dirancang ringan untuk server Linux (sangat nyaman di spesifikasi 4 core / 4 GB RAM).

Antarmuka menggunakan kombinasi tipografi **Plus Jakarta Sans** (display, navigasi, metrik) dan **Inter** (teks percakapan & formulir), lengkap dengan tema gelap & terang, streaming real-time via SSE, penyimpanan riwayat sesi di SQLite, serta panel telemetri host Linux.

## Fitur Utama

- **Chat Console Real-Time (SSE):** Memanggil `agy -p --output-format stream-json` secara non-interaktif dengan dukungan streaming teks, proses berpikir (*thoughts*), aktivitas tool, dan tombol **Hentikan** saat generasi berjalan.
- **Manajemen Sesi di SQLite:** Buat sesi baru, cari sesi (`Ctrl+K`), ubah nama, hapus, dan ekspor percakapan ke Markdown (`.md`). Otomatis meneruskan `--conversation <id>` ke `agy`.
- **Server & Runtime Telemetry:** Menampilkan data nyata dari host (CPU, RAM, Disk, OS, Python, status binary `agy`), total token tercatat, serta tombol **Uji Koneksi CLI**.
- **Pengaturan CLI:** Atur default model, reasoning effort, direktori workspace, batas waktu, dan toggle `--sandbox`.
- **Proteksi Opsional:** Mendukung `AGYDECK_ACCESS_TOKEN` untuk mengunci akses dashboard dengan modal login.
- **Demo Mode:** Set `AGYDECK_DEMO_MODE=true` di `.env` jika ingin menguji UI tanpa binary `agy`.

## Cara Menjalankan di Linux Server

### 1. Siapkan Antigravity CLI (`agy`)
Install Antigravity CLI sesuai dokumentasi resmi di https://antigravity.google/docs/getting-started, lalu lakukan login sekali lewat SSH:

```bash
agy
```

Saat dijalankan lewat SSH, `agy` otomatis masuk ke **Remote SSH OAuth flow**: buka URL yang ditampilkan di browser lokal Anda, login dengan akun Gemini Pro, lalu tempel kode otorisasi kembali ke terminal SSH.

Uji apakah mode headless berjalan:
```bash
agy -p "Halo, balas OK saja." --output-format json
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
│   ├── agy_runner.py   # Subprocess streaming runner & parser NDJSON untuk agy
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
