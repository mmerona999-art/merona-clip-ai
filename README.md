# MERONA CLIP AI v0.4.2

Aplikasi Streamlit untuk membuat 3, 5, atau 8 klip vertikal dari video YouTube atau video yang diunggah pengguna.

## Perubahan v0.4.2
- Memasang `yt-dlp[default]` agar paket challenge solver `yt-dlp-ejs` ikut terpasang.
- Menambahkan paket Python `deno` sebagai JavaScript runtime untuk tantangan YouTube.
- Mengaktifkan runtime Deno dan EJS GitHub fallback di konfigurasi yt-dlp.
- Tetap menggunakan format selector fleksibel `bestvideo*+bestaudio/best`.
- Transkripsi audio langsung dengan Whisper Tiny; tidak mengambil subtitle YouTube.

## Deploy ke Streamlit Community Cloud
1. Ekstrak ZIP ini.
2. Ganti `app.py`, `requirements.txt`, `README.md`, dan `.gitignore` di repo GitHub.
3. Commit perubahan dan tunggu aplikasi selesai restart/redeploy.
4. Coba kembali link YouTube publik.

Streamlit Cloud harus dapat mengunduh dependensi saat build. Paket `deno` memasang runtime Deno di lingkungan Python.

## Catatan penting
Pembaruan ini memperbaiki dukungan JavaScript challenge solver yang dibutuhkan yt-dlp untuk YouTube. Namun, tidak semua video dapat diunduh: video privat, berbayar, dibatasi usia/wilayah, membutuhkan login, atau diblokir oleh YouTube tetap dapat gagal. Untuk video seperti itu, gunakan fitur upload file video.

Whisper Tiny akan mengunduh model saat pertama kali digunakan. Video panjang dapat membutuhkan RAM dan waktu pemrosesan yang cukup besar.
