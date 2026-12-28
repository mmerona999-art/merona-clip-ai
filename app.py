import os
import subprocess
import tempfile
from pathlib import Path
import streamlit as st
import imageio_ffmpeg
import yt_dlp

APP_DIR = Path(__file__).parent
DOWNLOAD_DIR = APP_DIR / "downloads"
OUTPUT_DIR = APP_DIR / "outputs"
DOWNLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

st.set_page_config(page_title="MERONA CLIP AI", page_icon="✂️", layout="wide")

st.markdown("""
<style>
.main {background: #0b1020;}
.block-container {padding-top: 2rem; max-width: 1150px;}
.hero {background: linear-gradient(120deg,#171f38,#281b35); padding: 26px; border: 1px solid #343c58; border-radius: 18px;}
.hero h1 {margin:0;color:#fff;font-size:2.2rem;}
.hero p {color:#b9c3d8;margin:8px 0 0 0;}
.small-note {color:#aab4c8;font-size:0.88rem;}
.stButton>button {border-radius:10px;font-weight:650;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <h1>✂️ MERONA CLIP AI</h1>
  <p>Video clip studio · Import video · Choose moments · Export MP4</p>
</div>
""", unsafe_allow_html=True)

st.write("")
st.info("Versi awal: impor video, tentukan timestamp sendiri, lalu potong beberapa klip. Fitur AI pencari momen viral akan ditambahkan pada tahap berikutnya.")

if "video_path" not in st.session_state:
    st.session_state.video_path = None
if "video_name" not in st.session_state:
    st.session_state.video_name = None

st.subheader("1. Masukkan sumber video")
source_mode = st.radio("Pilih sumber", ["Upload file video", "Link YouTube"], horizontal=True)

if source_mode == "Upload file video":
    uploaded = st.file_uploader("Pilih video (MP4, MOV, MKV)", type=["mp4", "mov", "mkv", "webm"])
    if uploaded is not None:
        safe_name = Path(uploaded.name).name
        target = DOWNLOAD_DIR / safe_name
        target.write_bytes(uploaded.getbuffer())
        st.session_state.video_path = str(target)
        st.session_state.video_name = safe_name
        st.success(f"Video siap: {safe_name}")
else:
    url = st.text_input("Tempel URL YouTube", placeholder="https://www.youtube.com/watch?v=...")
    st.caption("Gunakan hanya video yang kamu miliki atau yang memang kamu punya izin untuk unduh dan olah.")
    if st.button("Ambil video", type="primary", disabled=not url.strip()):
        with st.spinner("Memeriksa dan mengambil video..."):
            try:
                outtmpl = str(DOWNLOAD_DIR / "%(id)s.%(ext)s")
                opts = {
                    "format": "best[height<=720][ext=mp4]/best[height<=720]/best",
                    "outtmpl": outtmpl,
                    "noplaylist": True,
                    "quiet": True,
                    "no_warnings": True,
                    "max_filesize": 2 * 1024 * 1024 * 1024,
                    "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
                }
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                    candidate = Path(ydl.prepare_filename(info))
                    if not candidate.exists():
                        matches = sorted(DOWNLOAD_DIR.glob(f"{info.get('id','')}.*"), key=lambda p:p.stat().st_mtime, reverse=True)
                        if matches:
                            candidate = matches[0]
                    if not candidate.exists():
                        raise RuntimeError("File hasil unduhan tidak ditemukan.")
                    st.session_state.video_path = str(candidate)
                    st.session_state.video_name = candidate.name
                st.success(f"Video berhasil disiapkan: {candidate.name}")
            except Exception as e:
                st.error("Video tidak berhasil diambil. Bisa jadi YouTube membatasi akses, video privat, atau format tidak didukung.")
                st.caption(str(e)[:700])

video_path = st.session_state.video_path
if video_path and Path(video_path).exists():
    st.divider()
    st.subheader("2. Video sumber")
    st.write(f"**{st.session_state.video_name}**")
    st.video(video_path)

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    st.divider()
    st.subheader("3. Pilih bagian klip")
    st.write("Masukkan waktu mulai dan selesai dalam detik. Contoh: 125 berarti menit 2 detik 5.")
    col1, col2, col3 = st.columns(3)
    with col1:
        start = st.number_input("Mulai (detik)", min_value=0.0, value=0.0, step=1.0)
    with col2:
        end = st.number_input("Selesai (detik)", min_value=1.0, value=30.0, step=1.0)
    with col3:
        clip_label = st.text_input("Nama klip", value="MERONA_CLIP_01")
    if st.button("Potong dan buat MP4", type="primary"):
        if end <= start:
            st.error("Waktu selesai harus lebih besar dari waktu mulai.")
        else:
            output = OUTPUT_DIR / f"{''.join(c if c.isalnum() or c in '-_' else '_' for c in clip_label)}.mp4"
            cmd = [
                ffmpeg, "-y", "-ss", str(start), "-i", video_path,
                "-t", str(end-start), "-c:v", "libx264", "-preset", "ultrafast",
                "-crf", "23", "-c:a", "aac", "-movflags", "+faststart", str(output)
            ]
            with st.spinner("Sedang memotong video..."):
                result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0 and output.exists():
                st.success("Klip berhasil dibuat!")
                st.video(str(output))
                st.download_button("Download klip MP4", data=output.read_bytes(), file_name=output.name, mime="video/mp4")
            else:
                st.error("Gagal memotong video.")
                st.code((result.stderr or "FFmpeg error")[-1800:])

    st.divider()
    st.subheader("4. Klip yang sudah dibuat")
    clips = sorted(OUTPUT_DIR.glob("*.mp4"), key=lambda p:p.stat().st_mtime, reverse=True)
    if clips:
        for clip in clips[:20]:
            with st.expander(clip.name):
                st.video(str(clip))
                st.download_button(f"Download {clip.name}", data=clip.read_bytes(), file_name=clip.name, mime="video/mp4", key=f"dl_{clip.name}")
    else:
        st.caption("Belum ada klip. Pilih timestamp lalu tekan Potong dan buat MP4.")
else:
    st.warning("Masukkan video terlebih dahulu untuk mulai memotong.")

st.divider()
st.markdown('<p class="small-note">MERONA CLIP AI · Starter MVP. AI viral-moment detection, subtitle otomatis, akun pengguna, dan pemrosesan cloud belum aktif pada versi ini.</p>', unsafe_allow_html=True)
