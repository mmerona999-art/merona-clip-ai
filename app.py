import os
import re
import tempfile
from pathlib import Path

import streamlit as st
import imageio_ffmpeg
from faster_whisper import WhisperModel
from yt_dlp import YoutubeDL

APP_TITLE = "MERONA CLIP AI"
st.set_page_config(page_title=APP_TITLE, page_icon="🎬", layout="wide")

def safe_name(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9_-]+", "_", value or "video")
    return value[:60] or "video"

def download_source(url: str, workdir: str) -> str:
    """Download video using yt-dlp + EJS JavaScript challenge support."""
    output = os.path.join(workdir, "source.%(ext)s")
    opts = {
        # Allow separate video/audio streams and fall back to a combined format.
        "format": "bestvideo*+bestaudio/best",
        "outtmpl": output,
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": False,
        "retries": 3,
        "fragment_retries": 3,
        "socket_timeout": 30,
        "extractor_retries": 3,
        # yt-dlp uses the installed Deno runtime for YouTube JS challenges.
        "js_runtimes": {"deno": {}},
        # EJS scripts are installed through yt-dlp[default]; GitHub is a fallback.
        "remote_components": ["ejs:github"],
    }
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    candidates = [
        p for p in Path(workdir).glob("source.*")
        if p.is_file() and p.suffix.lower() not in {".part", ".ytdl", ".json"}
    ]
    if not candidates:
        raise RuntimeError("Video selesai diproses yt-dlp tetapi file hasil unduhan tidak ditemukan.")
    # Prefer the merged MP4 when present.
    candidates.sort(key=lambda p: (p.suffix.lower() == ".mp4", p.stat().st_size), reverse=True)
    return str(candidates[0])

def extract_audio(video_path: str, wav_path: str):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    import subprocess
    cmd = [
        ffmpeg, "-y", "-i", video_path, "-vn", "-ac", "1",
        "-ar", "16000", "-c:a", "pcm_s16le", wav_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError("Gagal mengekstrak audio: " + (result.stderr[-1800:] or "ffmpeg error"))

def transcribe_audio(wav_path: str, language_choice: str):
    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    language = None if language_choice == "Otomatis" else ("id" if language_choice == "Indonesia" else "en")
    segments, info = model.transcribe(wav_path, language=language, vad_filter=True)
    rows = []
    for seg in segments:
        text = (seg.text or "").strip()
        if text:
            rows.append({"start": float(seg.start), "end": float(seg.end), "text": text})
    return rows, info

def rank_windows(segments, duration, clip_length, count):
    if duration <= clip_length:
        return [(0.0, duration)]
    # Score windows by speech density and attention-grabbing phrases.
    cues = ("ternyata", "rahasia", "penting", "menarik", "luar biasa", "kenapa",
            "bagaimana", "akhirnya", "masalah", "solusi", "wow", "important",
            "secret", "finally", "amazing", "why", "how", "the truth")
    step = max(8, clip_length // 3)
    candidates = []
    for start in range(0, max(1, int(duration - clip_length) + 1), step):
        end = min(duration, start + clip_length)
        relevant = [s for s in segments if s["end"] > start and s["start"] < end]
        words = sum(len(s["text"].split()) for s in relevant)
        cue_hits = sum(1 for s in relevant if any(c in s["text"].lower() for c in cues))
        speech = sum(max(0, min(s["end"], end) - max(s["start"], start)) for s in relevant)
        score = words + cue_hits * 18 + speech * 0.8
        candidates.append((score, float(start), float(end)))
    candidates.sort(reverse=True)
    chosen = []
    min_gap = clip_length * 0.55
    for _, start, end in candidates:
        if all(abs(start - old[0]) >= min_gap for old in chosen):
            chosen.append((start, end))
        if len(chosen) >= count:
            break
    if not chosen:
        chosen = [(0.0, min(duration, clip_length))]
    return sorted(chosen)

def make_clip(source, output, start, length):
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    import subprocess
    cmd = [
        ffmpeg, "-y", "-ss", str(start), "-i", source, "-t", str(length),
        "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280",
        "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", output
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError("Gagal membuat klip: " + (result.stderr[-1800:] or "ffmpeg error"))

st.title("🎬 MERONA CLIP AI")
st.caption("Buat klip pendek vertikal dari video YouTube atau video milik sendiri. Transkripsi dibuat langsung dari audio dengan Whisper, bukan subtitle YouTube.")

source_mode = st.radio("Sumber video", ["Link YouTube", "Upload video"], horizontal=True)
youtube_url = ""
uploaded = None
if source_mode == "Link YouTube":
    youtube_url = st.text_input("Link YouTube", placeholder="https://www.youtube.com/watch?v=...")
else:
    uploaded = st.file_uploader("Upload video", type=["mp4", "mov", "mkv", "webm"])

c1, c2, c3 = st.columns(3)
with c1:
    clip_count = st.selectbox("Jumlah klip", [3, 5, 8], index=0)
with c2:
    clip_length = st.selectbox("Durasi tiap klip", [30, 40, 45, 60], index=2)
with c3:
    language = st.selectbox("Bahasa audio", ["Otomatis", "Indonesia", "English"])

if st.button("🚀 Mulai buat klip", type="primary", use_container_width=True):
    if source_mode == "Link YouTube" and not youtube_url.strip():
        st.error("Masukkan link YouTube terlebih dahulu.")
        st.stop()
    if source_mode == "Upload video" and uploaded is None:
        st.error("Pilih file video terlebih dahulu.")
        st.stop()

    with st.spinner("Memproses video dan audio. Video panjang bisa membutuhkan waktu lebih lama..."):
        try:
            with tempfile.TemporaryDirectory(prefix="merona_") as workdir:
                if source_mode == "Link YouTube":
                    status = st.status("Mengunduh video dari YouTube...", expanded=True)
                    source = download_source(youtube_url.strip(), workdir)
                    status.update(label="Video berhasil diunduh.", state="complete")
                else:
                    suffix = Path(uploaded.name).suffix or ".mp4"
                    source = os.path.join(workdir, "uploaded" + suffix)
                    with open(source, "wb") as f:
                        f.write(uploaded.getbuffer())

                wav = os.path.join(workdir, "audio.wav")
                extract_audio(source, wav)
                st.write("Menganalisis audio dengan Whisper Tiny...")
                segments, whisper_info = transcribe_audio(wav, language)
                if not segments:
                    st.error("Tidak ditemukan ucapan yang dapat ditranskripsikan.")
                    st.stop()

                import subprocess
                probe = subprocess.run(
                    [imageio_ffmpeg.get_ffmpeg_exe(), "-i", source],
                    capture_output=True, text=True
                )
                meta = probe.stderr
                match = re.search(r"Duration: (\\d+):(\\d+):(\\d+(?:\\.\\d+)?)", meta)
                if not match:
                    raise RuntimeError("Tidak bisa membaca durasi video.")
                duration = int(match.group(1))*3600 + int(match.group(2))*60 + float(match.group(3))

                windows = rank_windows(segments, duration, clip_length, clip_count)
                results = []
                for i, (start, end) in enumerate(windows, 1):
                    out = os.path.join(workdir, f"merona_clip_{i:02d}.mp4")
                    make_clip(source, out, start, end-start)
                    results.append((i, start, end, Path(out).read_bytes()))

                st.success(f"Berhasil membuat {len(results)} klip.")
                st.caption(f"Bahasa terdeteksi: {getattr(whisper_info, 'language', 'tidak diketahui')}")
                for i, start, end, data in results:
                    st.subheader(f"Klip {i} · {int(start)}s–{int(end)}s")
                    st.video(data)
                    st.download_button(
                        f"⬇️ Download Klip {i}",
                        data=data,
                        file_name=f"merona_clip_{i:02d}.mp4",
                        mime="video/mp4",
                        key=f"download_{i}",
                        use_container_width=True
                    )
        except Exception as exc:
            message = str(exc)
            st.error(f"Proses gagal: {message}")
            if "Requested format is not available" in message or "Sign in to confirm" in message:
                st.info(
                    "YouTube mungkin membatasi akses video ini atau formatnya tidak tersedia untuk server. "
                    "Coba video publik lain, atau upload file video langsung. Pembaruan EJS/runtime membantu "
                    "tantangan JavaScript YouTube, tetapi tidak dapat melewati semua pembatasan akun, wilayah, "
                    "usia, atau video privat."
                )
            st.caption("Jika masalah berlanjut, periksa log aplikasi Streamlit untuk detail yt-dlp.")
