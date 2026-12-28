# MERONA CLIP AI v0.4

Versi 0.4 menganalisis **audio langsung dari video**. Aplikasi tidak mengambil subtitle YouTube dan tidak menyediakan input subtitle SRT/VTT.

## Fitur
- Input link YouTube atau upload video lokal.
- Ekstrak audio dari video dengan FFmpeg.
- Pengenalan percakapan menggunakan Whisper Tiny (CPU, int8).
- Deteksi otomatis kandidat momen berdasarkan transkripsi audio bertimestamp dan sinyal percakapan.
- Pilih 3, 5, atau 8 klip.
- Potong otomatis menjadi MP4 vertikal 9:16.
- Preview dan tombol unduh setiap klip.

## Deploy Streamlit
- Repository: `mmerona999-art/merona-clip-ai`
- Branch: `main`
- Main file path: `app.py`

Ganti file `app.py`, `requirements.txt`, dan `README.md` di repository dengan versi dari ZIP ini. `.gitignore` boleh tetap sama.

## Catatan penting
- Whisper Tiny mengenali ucapan langsung dari audio. Transkrip internal hanya dipakai untuk memberi timestamp dan menilai kandidat; aplikasi tidak mengunduh atau membaca subtitle YouTube.
- Pertama kali dijalankan, faster-whisper perlu mengunduh model Whisper Tiny (sekitar puluhan MB). Hosting harus mengizinkan unduhan model.
- Pemrosesan video 30–90 menit dapat memakan waktu lama dan sumber daya CPU/RAM, terutama pada Streamlit Cloud.
- Ranking kandidat masih heuristik berbasis transkripsi dan kepadatan percakapan, bukan jaminan viral atau pemahaman video multimodal.
- Jika YouTube membatasi pengunduhan, unggah file video yang kamu miliki atau punya izin untuk diproses.
