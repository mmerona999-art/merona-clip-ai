# MERONA CLIP AI v0.2

Prototype lokal untuk mengambil subtitle yang tersedia, meranking kandidat momen dari teks, memilih klip secara manual, dan mengekspor beberapa MP4 vertikal.

## Install (Windows)
Python 3.11/3.12 64-bit:
```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

## Catatan
- Versi ini masih prototipe lokal, belum website multi-user online.
- Ranking kandidat adalah heuristik teks subtitle, bukan AI semantik atau jaminan viral.
- RAM 4 GB: unduhan 30–90 menit dan ekspor dapat lama serta memerlukan ruang disk. Tutup aplikasi lain.
- YouTube mungkin membatasi akses atau subtitle. Gunakan video yang kamu miliki atau punya izin untuk mengolahnya.
- Jangan upload video, subtitle privat, cookie, token, atau kredensial ke GitHub.
