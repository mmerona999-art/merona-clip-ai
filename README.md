# MERONA CLIP AI v0.3

Versi ini mencoba membuat klip secara otomatis setelah tombol **Analisis & buat semua klip otomatis** ditekan.

## Fitur
- Link YouTube atau upload video lokal.
- Mengambil subtitle YouTube jika tersedia; bisa upload VTT/SRT sendiri.
- Ranking momen berbasis heuristik teks sederhana.
- Memilih hingga 3, 5, atau 8 kandidat tanpa memilih timestamp satu per satu.
- Memotong otomatis menjadi MP4 vertikal 9:16.
- Preview dan tombol unduh per klip.

## Deploy Streamlit
- Repository: `mmerona999-art/merona-clip-ai`
- Branch: `main`
- Main file path: `app.py`

## Catatan penting
- Ranking bukan model AI semantik dan tidak menjamin klip viral.
- Subtitle harus tersedia atau diunggah sendiri.
- Unduhan YouTube bisa dibatasi oleh YouTube/akses hosting. Gunakan video yang kamu miliki atau punya izin untuk diproses.
- Untuk video panjang, proses dapat memerlukan waktu dan ruang penyimpanan. Streamlit Cloud memiliki batas sumber daya.
