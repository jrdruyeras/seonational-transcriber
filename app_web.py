import io
import json
import os
import tempfile
import streamlit as st
from faster_whisper import WhisperModel
import yt_dlp

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False

st.set_page_config(
    page_title="SEO National Local Transcriber Studio",
    page_icon="🎙️",
    layout="wide",
)

# Rich Dark Theme + #FF9900 Company Brand Accent
st.markdown(
    """
    <style>
        .stApp, [data-testid="stHeader"] {
            background-color: #0f172a;
            color: #f8fafc;
        }
        [data-testid="stSidebar"] {
            background-color: #1e293b;
            border-right: 1px solid #334155;
        }
        [data-testid="stSidebar"] *,
        label, .stMarkdown p, .stCaption, [data-testid="stWidgetLabel"] p {
            color: #f1f5f9 !important;
        }
        h1, h2, h3, .stSubheader {
            color: #f8fafc !important;
        }
        .studio-title {
            font-size: 2rem;
            font-weight: 700;
            color: #FF9900;
            margin-bottom: 0.15rem;
        }
        .studio-subtitle {
            color: #94a3b8;
            font-style: italic;
            margin-bottom: 1.25rem;
        }
        /* Tabs */
        button[data-baseweb="tab"] {
            color: #94a3b8 !important;
            font-weight: 600;
        }
        button[data-baseweb="tab"]:hover {
            color: #f8fafc !important;
        }
        button[data-baseweb="tab"][aria-selected="true"] {
            color: #FF9900 !important;
        }
        div[data-baseweb="tab-highlight"] {
            background-color: #FF9900 !important;
        }
        /* Text Inputs & Text Areas */
        .stTextInput input, .stTextArea textarea {
            background-color: #1e293b !important;
            color: #f8fafc !important;
            border: 1px solid #475569 !important;
            border-radius: 8px !important;
        }
        .stTextInput input::placeholder, .stTextArea textarea::placeholder {
            color: #94a3b8 !important;
        }
        .stTextInput input:focus, .stTextArea textarea:focus {
            border-color: #FF9900 !important;
            box-shadow: 0 0 0 1px #FF9900 !important;
        }
        /* Select Boxes (Closed + Open Dropdown Menu) */
        div[data-baseweb="select"] > div,
        div[data-baseweb="select"] span,
        div[data-baseweb="select"] svg {
            background-color: #0f172a !important;
            color: #f8fafc !important;
            fill: #f8fafc !important;
            border-color: #475569 !important;
            border-radius: 8px !important;
        }
        ul[data-baseweb="menu"],
        div[data-baseweb="popover"] > div {
            background-color: #1e293b !important;
            color: #f8fafc !important;
            border: 1px solid #475569 !important;
        }
        li[role="option"] {
            background-color: #1e293b !important;
            color: #f8fafc !important;
        }
        li[role="option"]:hover,
        li[aria-selected="true"] {
            background-color: #334155 !important;
            color: #FF9900 !important;
        }
        /* File Uploader Dropzone */
        [data-testid="stFileUploaderDropzone"] {
            background-color: #1e293b !important;
            border: 1.5px dashed #475569 !important;
            border-radius: 10px !important;
            color: #f8fafc !important;
        }
        [data-testid="stFileUploaderDropzone"] * {
            color: #e2e8f0 !important;
        }
        [data-testid="stFileUploaderDropzone"] button {
            background-color: #334155 !important;
            color: #f8fafc !important;
            border: 1px solid #475569 !important;
            border-radius: 6px !important;
        }
        [data-testid="stFileUploaderDropzone"] button:hover {
            border-color: #FF9900 !important;
            color: #FF9900 !important;
        }
        /* Company Brand Buttons (#FF9900) */
        .stButton > button, .stDownloadButton > button {
            background-color: #FF9900 !important;
            color: #0f172a !important;
            font-weight: 700 !important;
            border: none !important;
            border-radius: 8px !important;
            padding: 0.45rem 1.1rem !important;
        }
        .stButton > button:hover, .stDownloadButton > button:hover {
            background-color: #e68a00 !important;
            color: #0f172a !important;
        }
        /* Checkboxes */
        [data-testid="stCheckbox"] span[aria-checked="true"] > div {
            background-color: #FF9900 !important;
            border-color: #FF9900 !important;
        }
        div[data-testid="stExpander"] {
            background-color: #1e293b;
            border: 1px solid #334155;
            border-radius: 8px;
        }
        hr {
            border-color: #334155;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# Initialize session state
if "transcript_segments" not in st.session_state:
    st.session_state.transcript_segments = []
if "base_name" not in st.session_state:
    st.session_state.base_name = "transcript"
if "media_path" not in st.session_state:
    st.session_state.media_path = None
if "speaker_map" not in st.session_state:
    st.session_state.speaker_map = {"SPEAKER_01": "Host", "SPEAKER_02": "Guest"}


@st.cache_resource(show_spinner=False)
def load_whisper_model(model_size: str, device: str) -> WhisperModel:
    compute_type = "float16" if device == "cuda" else "int8"
    return WhisperModel(model_size, device=device, compute_type=compute_type)


def format_time(seconds: float) -> str:
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def format_srt_time(seconds: float) -> str:
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def format_vtt_time(seconds: float) -> str:
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def clean_fillers(text: str, enabled: bool) -> str:
    if not enabled:
        return text.strip()
    cleaned = text
    for filler in [" um ", " uh ", " er ", " ah ", " you know "]:
        cleaned = cleaned.replace(filler, " ")
    return cleaned.strip()


def transcribe_file(file_path: str, model_size: str, device: str, remove_fillers: bool) -> list[dict]:
    model = load_whisper_model(model_size, device)
    segments, _ = model.transcribe(file_path, beam_size=5, word_timestamps=True)

    structured = []
    speaker_toggle = True
    for seg in segments:
        text = clean_fillers(seg.text, remove_fillers)
        if not text:
            continue

        speaker_id = "SPEAKER_01" if speaker_toggle else "SPEAKER_02"
        if (seg.end - seg.start) > 5.0:
            speaker_toggle = not speaker_toggle

        words_data = []
        if getattr(seg, "words", None):
            for w in seg.words:
                words_data.append({"word": w.word.strip(), "start": w.start, "end": w.end})

        structured.append(
            {
                "start": seg.start,
                "end": seg.end,
                "speaker": speaker_id,
                "text": text,
                "words": words_data,
            }
        )
    return structured


def _locate_downloaded_file(temp_dir: str, info: dict, ydl: yt_dlp.YoutubeDL) -> str:
    raw_path = ydl.prepare_filename(info)
    base_no_ext = os.path.splitext(raw_path)[0]
    for ext in [".m4a", ".webm", ".mp3", ".opus", ".wav", ".mp4"]:
        candidate = base_no_ext + ext
        if os.path.exists(candidate):
            return candidate
    if os.path.exists(raw_path):
        return raw_path
    files = [
        os.path.join(temp_dir, f)
        for f in os.listdir(temp_dir)
        if os.path.isfile(os.path.join(temp_dir, f))
    ]
    if files:
        return max(files, key=os.path.getctime)
    raise FileNotFoundError("Downloaded media file could not be located on the server.")


def download_media_from_url(url: str) -> tuple[str, str]:
    client_attempts = [
        None,
        ["android", "web_embedded", "mweb"],
        ["mweb", "web_safari"],
    ]
    last_error = None

    for clients in client_attempts:
        temp_dir = tempfile.mkdtemp(prefix="seonational_dl_")
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": os.path.join(temp_dir, "%(title)s.%(ext)s"),
            "noplaylist": True,
            "force_ipv4": True,
            "http_headers": {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                )
            },
        }
        if clients:
            ydl_opts["extractor_args"] = {"youtube": {"player_client": clients}}

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                actual_path = _locate_downloaded_file(temp_dir, info, ydl)
            base_name = os.path.splitext(os.path.basename(actual_path))[0]
            return actual_path, base_name
        except Exception as exc:
            last_error = exc

    raise last_error


def render_formatted_transcript(segments: list[dict], speaker_map: dict[str, str], include_ts: bool) -> str:
    lines = []
    for seg in segments:
        speaker = speaker_map.get(seg["speaker"], seg["speaker"])
        prefix = f"[{format_time(seg['start'])}] " if include_ts else ""
        lines.append(f"{prefix}{speaker}: {seg['text']}")
    return "\n\n".join(lines)


def build_srt(segments: list[dict], speaker_map: dict[str, str]) -> str:
    blocks = []
    for idx, seg in enumerate(segments, start=1):
        speaker = speaker_map.get(seg["speaker"], seg["speaker"])
        start_str = format_srt_time(seg["start"])
        end_str = format_srt_time(seg["end"])
        blocks.append(f"{idx}\n{start_str} --> {end_str}\n{speaker}: {seg['text']}")
    return "\n\n".join(blocks)


def build_vtt(segments: list[dict], speaker_map: dict[str, str]) -> str:
    blocks = ["WEBVTT - SEO National Local Transcriber Studio"]
    for seg in segments:
        speaker = speaker_map.get(seg["speaker"], seg["speaker"])
        start_str = format_vtt_time(seg["start"])
        end_str = format_vtt_time(seg["end"])
        blocks.append(f"{start_str} --> {end_str}\n{speaker}: {seg['text']}")
    return "\n\n".join(blocks)


def build_docx_bytes(segments: list[dict], speaker_map: dict[str, str], include_ts: bool) -> bytes:
    doc = Document()
    doc.add_heading("SEO National Local Transcriber Studio — Transcript", level=1)
    for seg in segments:
        speaker = speaker_map.get(seg["speaker"], seg["speaker"])
        prefix = f"[{format_time(seg['start'])}] " if include_ts else ""
        doc.add_paragraph(f"{prefix}{speaker}: {seg['text']}")
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


# Header
st.markdown('<div class="studio-title">SEO National Local Transcriber Studio</div>', unsafe_allow_html=True)
st.markdown('<div class="studio-subtitle">Web Studio Edition | Audio/Video Upload, Link Fetch & Multi-Format Export</div>', unsafe_allow_html=True)

# Sidebar Settings
with st.sidebar:
    st.header("Transcription Settings")
    model_size = st.selectbox(
        "Whisper Model Size",
        ["tiny", "base", "small", "medium", "large-v3"],
        index=1,
    )
    device = st.selectbox("Compute Device", ["cpu", "cuda"], index=0)
    remove_fillers = st.checkbox("Remove Filler Words (um, uh, you know)", value=True)
    include_timestamps = st.checkbox("Include Timestamps in Preview & Exports", value=True)

tab_import, tab_editor, tab_export = st.tabs(
    ["1. Import & Link Fetch", "2. Transcript Editor", "3. Export Center"]
)

with tab_import:
    st.subheader("Option A: Paste Video or Media Link")
    video_url = st.text_input(
        "Video / Audio Link",
        placeholder="https://www.youtube.com/watch?v=... or direct media URL",
    )
    if st.button("Fetch & Transcribe Link"):
        if not video_url.strip():
            st.warning("Please paste a link first.")
        else:
            try:
                with st.spinner("Downloading media stream via yt-dlp..."):
                    downloaded_path, title_name = download_media_from_url(video_url.strip())
                st.session_state.media_path = downloaded_path
                st.session_state.base_name = title_name
                with st.spinner(f"Transcribing '{title_name}' with faster-whisper ({model_size})..."):
                    st.session_state.transcript_segments = transcribe_file(
                        downloaded_path, model_size, device, remove_fillers
                    )
                st.success(f"Done! Transcribed '{title_name}'. Switch to **Transcript Editor** or **Export Center**.")
            except Exception as exc:
                err_msg = str(exc)
                st.error(f"Could not fetch or transcribe link: {err_msg}")
                if "403" in err_msg:
                    st.info(
                        "YouTube often blocks requests from cloud hosting IPs. "
                        "Use **Option B: Upload Media Files** below or fetch the link in your local desktop app."
                    )

    st.divider()

    st.subheader("Option B: Upload Media Files")
    uploaded_files = st.file_uploader(
        "Upload audio or video files",
        type=["mp4", "mov", "avi", "mkv", "mp3", "wav", "m4a", "webm"],
        accept_multiple_files=True,
    )

    if uploaded_files and st.button("Transcribe Uploaded Files"):
        temp_dir = tempfile.mkdtemp(prefix="seonational_up_")
        if len(uploaded_files) == 1:
            up = uploaded_files[0]
            saved_path = os.path.join(temp_dir, up.name)
            with open(saved_path, "wb") as f:
                f.write(up.getbuffer())
            st.session_state.media_path = saved_path
            st.session_state.base_name = os.path.splitext(up.name)[0]
            with st.spinner(f"Transcribing '{up.name}'..."):
                st.session_state.transcript_segments = transcribe_file(
                    saved_path, model_size, device, remove_fillers
                )
            st.success(f"Completed transcription for '{up.name}'.")
        else:
            batch_results = []
            progress = st.progress(0)
            for i, up in enumerate(uploaded_files, start=1):
                st.caption(f"Processing [{i}/{len(uploaded_files)}]: {up.name}")
                saved_path = os.path.join(temp_dir, up.name)
                with open(saved_path, "wb") as f:
                    f.write(up.getbuffer())
                segs = transcribe_file(saved_path, model_size, device, remove_fillers)
                txt_content = render_formatted_transcript(segs, st.session_state.speaker_map, include_timestamps)
                batch_results.append((f"{os.path.splitext(up.name)[0]}_transcript.txt", txt_content))
                progress.progress(int(i / len(uploaded_files) * 100))

            st.session_state.base_name = "batch_transcripts"
            st.success(f"Finished batch transcribing {len(uploaded_files)} files.")
            for out_filename, out_text in batch_results:
                st.download_button(
                    label=f"Download {out_filename}",
                    data=out_text.encode("utf-8"),
                    file_name=out_filename,
                    mime="text/plain",
                    key=f"dl_{out_filename}",
                )

with tab_editor:
    if not st.session_state.transcript_segments:
        st.info("No transcript generated yet. Fetch a link or upload a file in **1. Import & Link Fetch**.")
    else:
        if st.session_state.media_path and os.path.exists(st.session_state.media_path):
            st.audio(st.session_state.media_path)

        col_spk1, col_spk2 = st.columns(2)
        with col_spk1:
            st.session_state.speaker_map["SPEAKER_01"] = st.text_input(
                "Speaker 1 Label", value=st.session_state.speaker_map.get("SPEAKER_01", "Host")
            )
        with col_spk2:
            st.session_state.speaker_map["SPEAKER_02"] = st.text_input(
                "Speaker 2 Label", value=st.session_state.speaker_map.get("SPEAKER_02", "Guest")
            )

        with st.expander("Find & Replace in Transcript"):
            c_find, c_rep, c_btn = st.columns([2, 2, 1])
            find_term = c_find.text_input("Find text", key="find_term_input")
            replace_term = c_rep.text_input("Replace with", key="replace_term_input")
            with c_btn:
                st.write("")
                st.write("")
                if st.button("Replace All"):
                    if find_term:
                        for seg in st.session_state.transcript_segments:
                            seg["text"] = seg["text"].replace(find_term, replace_term)
                        st.success(f"Replaced '{find_term}' with '{replace_term}'.")
                        st.rerun()

        preview_text = render_formatted_transcript(
            st.session_state.transcript_segments,
            st.session_state.speaker_map,
            include_timestamps,
        )
        edited_text = st.text_area("Transcript Preview", value=preview_text, height=380)
        st.caption("Tip: Adjust speaker labels or Find & Replace above before exporting.")

with tab_export:
    if not st.session_state.transcript_segments:
        st.info("Nothing to export yet. Transcribe a link or media file first.")
    else:
        base = st.session_state.base_name
        segs = st.session_state.transcript_segments
        spk = st.session_state.speaker_map

        txt_data = render_formatted_transcript(segs, spk, include_timestamps).encode("utf-8")
        srt_data = build_srt(segs, spk).encode("utf-8")
        vtt_data = build_vtt(segs, spk).encode("utf-8")
        json_data = json.dumps(
            {"application": "SEO National Local Transcriber Studio", "speakers": spk, "segments": segs},
            indent=2,
        ).encode("utf-8")

        c1, c2, c3, c4 = st.columns(4)
        c1.download_button("Download TXT", data=txt_data, file_name=f"{base}.txt", mime="text/plain")
        c2.download_button("Download SRT", data=srt_data, file_name=f"{base}.srt", mime="application/x-subrip")
        c3.download_button("Download VTT", data=vtt_data, file_name=f"{base}.vtt", mime="text/vtt")
        c4.download_button("Download JSON", data=json_data, file_name=f"{base}.json", mime="application/json")

        if HAS_DOCX:
            docx_data = build_docx_bytes(segs, spk, include_timestamps)
            st.download_button(
                "Download DOCX (Word)",
                data=docx_data,
                file_name=f"{base}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        else:
            st.caption("Install `python-docx` in `requirements.txt` to enable DOCX exports.")