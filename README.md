# MERONA CLIP AI

Starter MVP untuk aplikasi pemotong klip video.

## Fitur versi awal
- Upload video lokal.
- Input URL YouTube melalui yt-dlp (jika video dapat diakses dan pengunduhan diizinkan).
- Preview video.
- Memotong video berdasarkan timestamp yang dipilih manual.
- Mengunduh hasil MP4.

## Menjalankan di Windows

1. Install Python 3.11 atau 3.12 64-bit.
2. Ekstrak folder proyek.
3. Buka CMD di folder proyek.
4. Jalankan:

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

Browser akan membuka alamat lokal Streamlit, biasanya http://localhost:8501.

## Catatan penting
- Ini adalah MVP lokal, bukan layanan multi-user yang sudah online.
- RAM 4 GB: gunakan video pendek/resolusi rendah dahulu. Video 30–90 menit dapat membutuhkan ruang disk dan waktu proses yang besar.
- YouTube dapat membatasi unduhan. Gunakan hanya konten yang kamu miliki atau punya izin untuk mengunduh dan mengolahnya, serta patuhi ketentuan platform dan hak cipta.
- Fitur AI pencari momen viral, subtitle otomatis, login pengguna, database, dan hosting cloud belum termasuk. Fitur tersebut akan dikembangkan bertahap.
- Jangan commit video sumber, hasil ekspor, password, cookie, atau token ke GitHub.
