import os
import re
import glob
import tempfile
import subprocess
from pathlib import Path

import streamlit as st
import yt_dlp
import imageio_ffmpeg
from faster_whisper import WhisperModel

st.set_page_config(page_title="MERONA CLIP AI", page_icon="✂️", layout="wide")
st.title("✂️ MERONA CLIP AI")
st.caption("v0.4 · Analisis audio langsung, tanpa mengambil subtitle YouTube.")

st.info(
    "Masukkan link YouTube atau unggah video. Aplikasi mengambil audio dari video, "
    "mengenali percakapan dengan Whisper Tiny, memilih momen secara otomatis, "
    "lalu membuat klip MP4 vertikal. Tidak ada pengambilan atau upload subtitle."
)

url = st.text_input("Link video YouTube", placeholder="https://www.youtube.com/watch?v=...")
uploaded_video = st.file_uploader("Atau unggah video sendiri", type=["mp4", "mov", "mkv", "webm"])
clip_len = st.selectbox("Durasi setiap klip (detik)", [30, 40, 45, 60], index=2)
max_clips = st.selectbox("Jumlah klip otomatis", [3, 5, 8], index=1)
language_choice = st.selectbox(
    "Bahasa percakapan",
    ["Deteksi otomatis", "Indonesia", "English"],
    index=0,
    help="Pilih Deteksi otomatis jika video mencampur bahasa atau kamu tidak yakin."
)

HOOKS = {
    "ternyata", "rahasia", "gila", "serius", "mengejutkan", "akhirnya", "kenapa",
    "bagaimana", "percaya", "parah", "lucu", "kocak", "marah", "hebat", "terbaik",
    "terburuk", "menang", "kalah", "juara", "wow", "actually", "secret", "crazy",
    "seriously", "shocking", "finally", "why", "how", "believe", "funny", "amazing",
    "worst", "best", "winner", "fail"
}

def run_command(cmd):
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or "Perintah media gagal.")[-1800:])
    return result

def get_video_info(url):
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(url, download=False)

def download_source(url, workdir):
    out = os.path.join(workdir, "source.%(ext)s")
    opts = {
        "format": "best[height<=480][ext=mp4]/best[height<=480]/best",
        "outtmpl": out,
        "quiet": True,
        "no_warnings": True,
        "merge_output_format": "mp4",
        "noplaylist": True,
        "retries": 3,
        "fragment_retries": 3,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    candidates = [
        p for p in glob.glob(os.path.join(workdir, "source.*"))
        if p.lower().endswith((".mp4", ".mkv", ".webm", ".mov"))
    ]
    if not candidates:
        raise RuntimeError("Video sumber tidak berhasil diunduh. Coba unggah file video langsung.")
    return candidates[0]

def get_media_duration(ffmpeg, source):
    result = subprocess.run(
        [ffmpeg, "-i", source],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", result.stderr or "")
    if not match:
        return 0.0
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)

def extract_audio(ffmpeg, source, wav_path):
    run_command([
        ffmpeg, "-y", "-i", source, "-vn", "-ac", "1", "-ar", "16000",
        "-c:a", "pcm_s16le", wav_path
    ])

@st.cache_resource(show_spinner=False)
def load_whisper_model():
    # Model tiny berjalan di CPU dengan kuantisasi int8 agar lebih ringan.
    return WhisperModel("tiny", device="cpu", compute_type="int8")

def transcribe_audio(wav_path, language_choice):
    model = load_whisper_model()
    language = {"Indonesia": "id", "English": "en"}.get(language_choice)
    segments, info = model.transcribe(
        wav_path,
        language=language,
        beam_size=1,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
        condition_on_previous_text=False,
    )
    transcript = []
    for segment in segments:
        text = re.sub(r"\s+", " ", segment.text).strip()
        if text:
            transcript.append({
                "start": float(segment.start),
                "end": float(segment.end),
                "text": text,
                "confidence": max(0.0, min(1.0, 1.0 - float(segment.no_speech_prob))),
            })
    return transcript, info

def rank_windows(segments, duration, length, limit):
    if not segments or duration <= 0:
        return []
    step = max(8, length // 3)
    candidates = []
    start = 0.0
    while start < max(1.0, duration - 3):
        end = min(start + length, duration)
        relevant = [s for s in segments if start <= s["start"] < end]
        words = re.findall(
            r"\b[\wÀ-ÿ]+\b",
            " ".join(s["text"] for s in relevant).lower()
        )
        if len(words) >= 8:
            unique_ratio = len(set(words)) / max(1, len(words))
            hook_count = sum(1 for word in words if word in HOOKS)
            punctuation = sum(s["text"].count(ch) for s in relevant for ch in "?!")
            confidence = sum(s["confidence"] for s in relevant) / len(relevant)
            speech_seconds = sum(max(0.0, min(s["end"], end) - max(s["start"], start)) for s in relevant)
            speech_density = min(1.0, speech_seconds / max(1.0, end - start))
            # Ranking heuristik atas hasil pengenalan audio; bukan jaminan viral.
            score = (
                min(len(words), 220) * 0.10
                + hook_count * 2.0
                + punctuation * 0.7
                + unique_ratio * 7.0
                + confidence * 5.0
                + speech_density * 8.0
            )
            candidates.append({
                "start": start,
                "end": end,
                "score": round(score, 2),
                "words": len(words),
            })
        start += step

    candidates.sort(key=lambda item: item["score"], reverse=True)
    chosen = []
    for candidate in candidates:
        if all(
            candidate["end"] <= item["start"] or candidate["start"] >= item["end"]
            for item in chosen
        ):
            chosen.append(candidate)
        if len(chosen) >= limit:
            break
    return sorted(chosen, key=lambda item: item["start"])

def cut_clip(ffmpeg, source, output, start, duration):
    vf = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280"
    run_command([
        ffmpeg, "-y", "-ss", str(start), "-i", source, "-t", str(duration),
        "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", output
    ])

if st.button("🚀 Analisis audio & buat semua klip", type="primary", use_container_width=True):
    if not url.strip() and uploaded_video is None:
        st.error("Masukkan link YouTube atau unggah video terlebih dahulu.")
        st.stop()

    with tempfile.TemporaryDirectory() as workdir:
        try:
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            progress = st.progress(0, text="Menyiapkan video...")
            source = None
            duration = 0.0

            if uploaded_video is not None:
                source = os.path.join(workdir, Path(uploaded_video.name).name)
                with open(source, "wb") as file:
                    file.write(uploaded_video.getbuffer())
                progress.progress(12, text="Video berhasil diunggah.")
            else:
                progress.progress(5, text="Memeriksa informasi video (tanpa mengambil subtitle)...")
                info = get_video_info(url.strip())
                duration = float(info.get("duration") or 0)
                progress.progress(12, text="Mengunduh video sumber...")
                source = download_source(url.strip(), workdir)

            actual_duration = get_media_duration(ffmpeg, source)
            if actual_duration > 0:
                duration = actual_duration

            wav_path = os.path.join(workdir, "audio_16khz_mono.wav")
            progress.progress(22, text="Mengambil audio langsung dari video...")
            extract_audio(ffmpeg, source, wav_path)

            progress.progress(30, text="Memuat Whisper Tiny (pertama kali dapat mengunduh model)...")
            progress.progress(35, text="Mengenali percakapan dari audio. Proses bisa memerlukan waktu...")
            segments, audio_info = transcribe_audio(wav_path, language_choice)
            if not segments:
                st.error("Tidak ditemukan percakapan yang bisa dikenali. Pastikan video memiliki audio yang jelas.")
                st.stop()

            if duration <= 0:
                duration = max(segment["end"] for segment in segments)

            progress.progress(65, text="Menganalisis hasil pengenalan audio dan memilih momen...")
            clips = rank_windows(segments, duration, clip_len, max_clips)
            if not clips:
                st.error("Belum ditemukan cukup percakapan untuk membuat klip. Coba durasi klip yang lebih pendek.")
                st.stop()

            output_dir = os.path.join(workdir, "hasil_klip")
            os.makedirs(output_dir, exist_ok=True)
            results = []
            for index, candidate in enumerate(clips, 1):
                output = os.path.join(output_dir, f"MERONA_CLIP_{index:02d}.mp4")
                actual_length = min(candidate["end"] - candidate["start"], duration - candidate["start"])
                cut_clip(ffmpeg, source, output, candidate["start"], actual_length)
                results.append((output, candidate))
                progress.progress(
                    65 + int(35 * index / len(clips)),
                    text=f"Membuat klip {index} dari {len(clips)}..."
                )

            st.success(f"Selesai! {len(results)} klip MP4 berhasil dibuat.")
            detected_language = getattr(audio_info, "language", None) or "tidak diketahui"
            st.caption(f"Bahasa audio terdeteksi: {detected_language}. Analisis dilakukan dari audio video, bukan subtitle.")
            for index, (path, candidate) in enumerate(results, 1):
                mins, secs = divmod(int(candidate["start"]), 60)
                st.markdown(
                    f"**Klip {index} · mulai {mins:02d}:{secs:02d} · skor kandidat {candidate['score']}**"
                )
                st.video(path)
                with open(path, "rb") as file:
                    st.download_button(
                        f"⬇️ Unduh Klip {index}",
                        data=file.read(),
                        file_name=f"MERONA_CLIP_{index:02d}.mp4",
                        mime="video/mp4",
                        key=f"download_clip_{index}",
                    )
        except Exception as error:
            st.error(f"Proses gagal: {error}")
            st.caption(
                "Catatan: Whisper Tiny perlu mengunduh model pada penggunaan pertama dan memerlukan CPU/RAM. "
                "Jika unduhan YouTube dibatasi, unggah video yang kamu miliki atau punya izin untuk diproses."
            )

st.divider()
st.caption(
    "MERONA CLIP AI v0.4 · Whisper Tiny · CPU int8 · Tidak menggunakan subtitle YouTube maupun file SRT/VTT."
)
