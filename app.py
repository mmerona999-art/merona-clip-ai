import re, subprocess
from pathlib import Path
from datetime import timedelta
import streamlit as st
import imageio_ffmpeg
import yt_dlp

BASE=Path(__file__).parent
for name in ("downloads","captions","outputs"):
    (BASE/name).mkdir(exist_ok=True)
DOWNLOADS, CAPTIONS, OUTPUTS=[BASE/x for x in ("downloads","captions","outputs")]
st.set_page_config(page_title="MERONA CLIP AI",page_icon="✂️",layout="wide")
st.markdown("""<style>.stApp{background:#0b1020}.block-container{max-width:1150px;padding-top:2rem}.hero{padding:25px;border-radius:18px;background:linear-gradient(120deg,#171f38,#34203b);border:1px solid #3b4561}.hero h1{color:white;margin:0}.hero p{color:#c1c9d9;margin:6px 0 0}</style>""",unsafe_allow_html=True)
st.markdown('<div class="hero"><h1>✂️ MERONA CLIP AI</h1><p>Find promising moments · Review manually · Export clips</p></div>',unsafe_allow_html=True)
st.warning("Versi 0.2 adalah prototipe ringan. Rekomendasi saat ini menggunakan ranking teks subtitle, bukan prediksi viral yang dijamin atau AI semantik penuh.")

def ts(s):
    p=s.replace(",",".").split(":")
    try:
        if len(p)==3:return float(p[0])*3600+float(p[1])*60+float(p[2])
        if len(p)==2:return float(p[0])*60+float(p[1])
    except: pass
    return None
def read_sub(path):
    raw=Path(path).read_text(encoding="utf-8",errors="ignore")
    raw=re.sub(r"<[^>]+>","",raw)
    cues=[]
    for block in re.split(r"\n\s*\n",raw):
        lines=[x.strip() for x in block.splitlines() if x.strip()]
        ix=next((i for i,x in enumerate(lines) if "-->" in x),None)
        if ix is None: continue
        pair=lines[ix].split("-->")
        a,b=ts(pair[0].strip().split()[0]),ts(pair[1].strip().split()[0])
        txt=re.sub(r"\s+"," "," ".join(lines[ix+1:])).strip()
        if a is not None and b is not None and txt:cues.append((a,b,txt))
    return cues
HOOKS=["ternyata","serius","gila","parah","rahasia","bayangkan","mengejutkan","jujur","akhirnya","kenapa","bagaimana","lucu","kaget","mustahil","percaya","actually","crazy","secret","imagine","shocking","honestly","finally","why","how","funny","unbelievable","truth"]
def analyze(cues):
    if not cues:return []
    last=max(x[1] for x in cues); out=[]; start=0
    while start<last:
        end=min(start+40,last); seg=[c for c in cues if c[0]<end and c[1]>start]
        text=" ".join(c[2] for c in seg); words=re.findall(r"\w+",text.lower())
        if len(words)>=12:
            low=text.lower(); hits=sum(low.count(w) for w in HOOKS)
            score=min(99,round(35+min(hits*5,25)+min(text.count("?")*4,12)+min(text.count("!")*3,9)+min(len(words)/45,2)*8+len(set(words))/len(words)*10))
            out.append({"start":start,"end":end,"score":score,"text":text[:250]})
        start+=20
    out.sort(key=lambda x:x["score"],reverse=True)
    picked=[]
    for x in out:
        if all(abs(x["start"]-y["start"])>=26 for y in picked):picked.append(x)
        if len(picked)==15:break
    return picked
def clock(x):return str(timedelta(seconds=int(x)))
if "url" not in st.session_state:st.session_state.url=""
if "video" not in st.session_state:st.session_state.video=""
if "candidates" not in st.session_state:st.session_state.candidates=[]
if "info" not in st.session_state:st.session_state.info=None

st.header("1 · Sumber video")
mode=st.radio("Pilih sumber",["Link YouTube","Upload video"],horizontal=True)
if mode=="Link YouTube":
    url=st.text_input("Link YouTube",placeholder="https://www.youtube.com/watch?v=...")
    st.caption("Gunakan video milik sendiri atau yang kamu punya izin untuk mengunduh dan mengolah.")
    c1,c2=st.columns(2)
    if c1.button("Periksa video & ambil subtitle",type="primary",disabled=not url.strip()):
        try:
            opts={"skip_download":True,"writesubtitles":True,"writeautomaticsub":True,"subtitleslangs":["id","en"],"subtitlesformat":"vtt","outtmpl":str(CAPTIONS/"%(id)s.%(ext)s"),"quiet":True,"no_warnings":True,"noplaylist":True}
            with st.spinner("Memeriksa video dan subtitle..."):
                with yt_dlp.YoutubeDL(opts) as ydl: info=ydl.extract_info(url,download=True)
            st.session_state.url=url;st.session_state.info=info
            st.success(f"{info.get('title','Video')} · {clock(info.get('duration') or 0)}")
        except Exception as e:st.error("Tidak dapat mengambil metadata/subtitle. Video mungkin dibatasi atau subtitle tidak tersedia.");st.caption(str(e)[:350])
    if c2.button("Download video 480p untuk dipotong",disabled=not st.session_state.info):
        try:
            opts={"format":"best[height<=480][ext=mp4]/best[height<=480]/best","outtmpl":str(DOWNLOADS/"%(id)s.%(ext)s"),"quiet":True,"no_warnings":True,"noplaylist":True,"merge_output_format":"mp4","max_filesize":1500*1024*1024,"ffmpeg_location":imageio_ffmpeg.get_ffmpeg_exe()}
            with st.spinner("Mengunduh video..."):
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info=ydl.extract_info(st.session_state.url,download=True); p=Path(ydl.prepare_filename(info))
            if not p.exists():
                matches=list(DOWNLOADS.glob(info.get("id","")+"*"));p=matches[0] if matches else p
            if p.exists():st.session_state.video=str(p);st.success("Video siap dipotong.")
            else:st.error("File unduhan tidak ditemukan.")
        except Exception as e:st.error("Unduhan gagal atau dibatasi.");st.caption(str(e)[:350])
else:
    up=st.file_uploader("Upload MP4/MOV/MKV",type=["mp4","mov","mkv"])
    if up:
        p=DOWNLOADS/Path(up.name).name;p.write_bytes(up.getbuffer());st.session_state.video=str(p);st.success("Video siap.")

st.divider();st.header("2 · Analisis subtitle")
sub=st.file_uploader("Upload subtitle VTT/SRT jika tidak tersedia dari YouTube",type=["vtt","srt"])
if sub:
    p=CAPTIONS/Path(sub.name).name;p.write_bytes(sub.getbuffer())
subs=sorted(list(CAPTIONS.glob("*.vtt"))+list(CAPTIONS.glob("*.srt")),key=lambda p:p.stat().st_mtime,reverse=True)
if subs:
    chosen=st.selectbox("Pilih file subtitle",[str(x) for x in subs])
    if st.button("Analisis & cari rekomendasi klip",type="primary"):
        with st.spinner("Menganalisis teks subtitle..."):
            st.session_state.candidates=analyze(read_sub(chosen))
        if st.session_state.candidates:st.success(f"{len(st.session_state.candidates)} kandidat ditemukan.")
        else:st.warning("Subtitle kosong atau terlalu sedikit teks.")
else:st.info("Periksa link YouTube untuk mengambil subtitle, atau upload file subtitle VTT/SRT.")
if st.session_state.candidates:
    st.divider();st.header("3 · Pilih klip")
    opts=[f"Klip {i+1:02d} · skor {x['score']}/99 · {clock(x['start'])}–{clock(x['end'])}" for i,x in enumerate(st.session_state.candidates)]
    selected=st.multiselect("Pilih klip yang ingin dibuat",opts,default=opts[:3])
    mapping=dict(zip(opts,st.session_state.candidates))
    for label in selected:
        x=mapping[label]
        with st.expander(label):st.write(x["text"]);st.caption("Skor ranking heuristik, bukan jaminan viral.")
    if selected and st.session_state.video and st.button("EXPORT SEMUA KLIP",type="primary"):
        ff=imageio_ffmpeg.get_ffmpeg_exe();bar=st.progress(0)
        for i,label in enumerate(selected):
            x=mapping[label];out=OUTPUTS/f"MERONA_CLIP_{i+1:02d}_{int(x['start'])}.mp4"
            cmd=[ff,"-y","-ss",str(x["start"]),"-i",st.session_state.video,"-t",str(x["end"]-x["start"]),"-vf","scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2","-c:v","libx264","-preset","ultrafast","-crf","25","-c:a","aac","-b:a","96k","-movflags","+faststart",str(out)]
            subprocess.run(cmd,capture_output=True);bar.progress((i+1)/len(selected))
        st.success("Export selesai. Lihat hasil di bawah.")
    elif selected:st.info("Download video sumber terlebih dahulu sebelum export.")
if st.session_state.video and Path(st.session_state.video).exists():
    with st.expander("Preview video sumber"):st.video(st.session_state.video)
clips=sorted(OUTPUTS.glob("*.mp4"),key=lambda p:p.stat().st_mtime,reverse=True)
if clips:
    st.divider();st.header("4 · Hasil klip")
    for p in clips:
        with st.expander(p.name):
            st.video(str(p));st.download_button("Download MP4",p.read_bytes(),file_name=p.name,mime="video/mp4",key="dl"+p.name)
st.caption("MERONA CLIP AI v0.2 · Analisis transkrip berbasis ranking teks ringan. AI semantik, subtitle burn-in, akun multi-user, dan hosting cloud belum aktif.")
