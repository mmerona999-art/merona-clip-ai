import os
import re
import glob
import tempfile
import subprocess
from pathlib import Path

import streamlit as st
import yt_dlp
import imageio_ffmpeg

st.set_page_config(page_title="MERONA CLIP AI", page_icon="✂️", layout="wide")

st.title("✂️ MERONA CLIP AI")
st.caption("v0.3 · Otomatis memilih momen dari subtitle dan membuat klip MP4.")

st.info(
    "Masukkan link YouTube. Aplikasi akan mencoba mengambil subtitle, memilih hingga 5 momen, "
    "mengunduh video sumber maksimal 480p, lalu membuat klip vertikal secara otomatis. "
    "Hasil ranking adalah perkiraan berbasis teks, bukan jaminan viral."
)

url = st.text_input("Link video YouTube", placeholder="https://www.youtube.com/watch?v=...")
uploaded_video = st.file_uploader("Atau unggah video sendiri (opsional)", type=["mp4", "mov", "mkv"])
uploaded_sub = st.file_uploader("Subtitle sendiri jika subtitle YouTube tidak tersedia (opsional)", type=["vtt", "srt"])
clip_len = st.selectbox("Durasi setiap klip", [30, 40, 45, 60], index=2)
max_clips = st.selectbox("Jumlah klip otomatis", [3, 5, 8], index=1)

HOOKS = {
    "ternyata", "rahasia", "gila", "serius", "mengejutkan", "akhirnya", "kenapa",
    "bagaimana", "ternyata", "percaya", "parah", "lucu", "kocak", "marah",
    "hebat", "terbaik", "terburuk", "menang", "kalah", "juara", "wow",
    "actually", "secret", "crazy", "seriously", "shocking", "finally", "why",
    "how", "believe", "funny", "amazing", "worst", "best", "winner", "fail"
}

def parse_timestamp(ts):
    ts = ts.replace(',', '.')
    parts = ts.split(':')
    try:
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
    except Exception:
        return None
    return None

def read_subtitle(path):
    raw = Path(path).read_text(encoding="utf-8", errors="ignore")
    raw = re.sub(r'<[^>]+>', ' ', raw)
    lines = []
    for line in raw.splitlines():
        line = line.strip().replace('\ufeff', '')
        if not line or line.upper().startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        if '-->' in line or re.fullmatch(r'\d+', line):
            continue
        if line.startswith(("Kind:", "Language:")):
            continue
        lines.append(line)
    # VTT/SRT cues are approximated by matching timestamps in the original file.
    cues = []
    chunks = re.split(r'\n\s*\n', Path(path).read_text(encoding="utf-8", errors="ignore"))
    for chunk in chunks:
        m = re.search(r'(\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}\s*-->\s*(\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}', chunk)
        if not m:
            continue
        times = re.findall(r'(\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}', m.group(0))
        if len(times) < 2:
            continue
        start, end = parse_timestamp(times[0]), parse_timestamp(times[1])
        txt = re.sub(r'<[^>]+>', ' ', chunk[m.end():])
        txt = re.sub(r'\s+', ' ', txt).strip()
        if start is not None and txt:
            cues.append((start, txt))
    return cues

def rank_windows(cues, duration, length, limit):
    if not cues:
        return []
    step = max(10, length // 2)
    candidates = []
    start = 0
    while start < max(1, duration - 5):
        end = min(start + length, duration)
        words = []
        for t, txt in cues:
            if start <= t < end:
                words.extend(re.findall(r'\b[\wÀ-ÿ]+\b', txt.lower()))
        if len(words) >= 12:
            unique_ratio = len(set(words)) / max(1, len(words))
            hook_count = sum(1 for w in words if w in HOOKS)
            question_count = sum(1 for _, txt in cues if start <= _ < end for _ in re.findall(r'\?', txt))
            exclaim_count = sum(1 for t, txt in cues if start <= t < end for _ in re.findall(r'!', txt))
            score = min(len(words), 180) * 0.12 + hook_count * 2.2 + question_count * 1.4 + exclaim_count * 1.0 + unique_ratio * 8
            candidates.append({"start": start, "end": end, "score": round(score, 2), "words": len(words)})
        start += step
    candidates.sort(key=lambda x: x["score"], reverse=True)
    chosen = []
    for c in candidates:
        if all(c["end"] <= x["start"] or c["start"] >= x["end"] for x in chosen):
            chosen.append(c)
        if len(chosen) >= limit:
            break
    return sorted(chosen, key=lambda x: x["start"])

def get_video_info_and_subs(url, workdir):
    opts = {
        "quiet": True, "no_warnings": True, "skip_download": True,
        "writesubtitles": True, "writeautomaticsub": True,
        "subtitleslangs": ["id", "en", "id-orig", "en-orig"],
        "subtitlesformat": "vtt/best",
        "outtmpl": os.path.join(workdir, "source.%(ext)s"),
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    subs = glob.glob(os.path.join(workdir, "*.vtt")) + glob.glob(os.path.join(workdir, "*.srt"))
    return info, subs

def download_source(url, workdir):
    out = os.path.join(workdir, "source.%(ext)s")
    opts = {
        "format": "best[height<=480][ext=mp4]/best[height<=480]/best",
        "outtmpl": out, "quiet": True, "no_warnings": True,
        "merge_output_format": "mp4", "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    files = [p for p in glob.glob(os.path.join(workdir, "source.*")) if p.lower().endswith((".mp4", ".mkv", ".webm", ".mov"))]
    if not files:
        raise RuntimeError("Video sumber tidak berhasil diunduh.")
    return files[0]

def cut_clip(ffmpeg, source, output, start, duration):
    vf = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280"
    cmd = [
        ffmpeg, "-y", "-ss", str(start), "-i", source, "-t", str(duration),
        "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", output
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr[-1200:])

if st.button("🚀 Analisis & buat semua klip otomatis", type="primary", use_container_width=True):
    if not url.strip() and uploaded_video is None:
        st.error("Masukkan link YouTube atau unggah video terlebih dahulu.")
        st.stop()

    with tempfile.TemporaryDirectory() as workdir:
        try:
            progress = st.progress(0, text="Menyiapkan sumber video...")
            source = None
            info = {}
            if uploaded_video is not None:
                source = os.path.join(workdir, uploaded_video.name)
                with open(source, "wb") as f:
                    f.write(uploaded_video.getbuffer())
                duration = 0
                progress.progress(15, text="Video berhasil diunggah.")
            else:
                progress.progress(5, text="Memeriksa video dan mengambil subtitle...")
                info, subtitle_files = get_video_info_and_subs(url.strip(), workdir)
                duration = float(info.get("duration") or 0)
                progress.progress(25, text="Mencari subtitle...")
                if uploaded_sub is not None:
                    sub_path = os.path.join(workdir, uploaded_sub.name)
                    with open(sub_path, "wb") as f:
                        f.write(uploaded_sub.getbuffer())
                elif subtitle_files:
                    sub_path = subtitle_files[0]
                else:
                    st.error("Subtitle YouTube tidak ditemukan. Unggah file VTT/SRT pada kolom subtitle, lalu coba lagi.")
                    st.stop()

            if uploaded_sub is not None:
                sub_path = os.path.join(workdir, uploaded_sub.name)
                with open(sub_path, "wb") as f:
                    f.write(uploaded_sub.getbuffer())

            cues = read_subtitle(sub_path)
            if not cues:
                st.error("Subtitle tidak terbaca. Coba file VTT atau SRT lain.")
                st.stop()

            if duration <= 0:
                duration = max(t for t, _ in cues) + clip_len

            clips = rank_windows(cues, duration, clip_len, max_clips)
            if not clips:
                st.error("Belum ditemukan cukup teks untuk membuat kandidat klip.")
                st.stop()

            progress.progress(40, text=f"Ditemukan {len(clips)} kandidat. Menyiapkan video sumber...")
            if source is None:
                source = download_source(url.strip(), workdir)

            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            output_dir = os.path.join(workdir, "hasil_klip")
            os.makedirs(output_dir, exist_ok=True)
            results = []
            for i, c in enumerate(clips, 1):
                out = os.path.join(output_dir, f"MERONA_CLIP_{i:02d}.mp4")
                cut_clip(ffmpeg, source, out, c["start"], c["end"] - c["start"])
                results.append((out, c))
                progress.progress(40 + int(60 * i / len(clips)), text=f"Membuat klip {i} dari {len(clips)}...")

            st.success(f"Selesai! {len(results)} klip sudah dibuat.")
            for i, (path, c) in enumerate(results, 1):
                mins, secs = divmod(int(c["start"]), 60)
                st.markdown(f"**Klip {i} · mulai {mins:02d}:{secs:02d} · skor {c['score']}**")
                st.video(path)
                with open(path, "rb") as f:
                    st.download_button(
                        f"⬇️ Unduh Klip {i}",
                        data=f.read(),
                        file_name=f"MERONA_CLIP_{i:02d}.mp4",
                        mime="video/mp4",
                        key=f"download_{i}"
                    )
        except Exception as e:
            st.error(f"Proses gagal: {e}")
            st.caption("Catatan: akses subtitle atau unduhan YouTube dapat dibatasi. Coba video yang kamu miliki izinnya, atau unggah video dan subtitle sendiri.")
