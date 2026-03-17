#!/usr/bin/env python3
"""
Real-time desktop audio transcription via OpenAI (default) or local faster-whisper.
"""

import os
import sys
import time
import subprocess
import requests
from datetime import datetime
from pathlib import Path
import json
import re
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
SEG_SEC = int(os.environ.get("SEG_SEC", "2"))  # أقل طلبات = أقل حمل
OUT_DIR = Path(os.environ.get("OUT_DIR", str(BASE_DIR / "transcripts")))
OUT_DIR.mkdir(parents=True, exist_ok=True)
# Use the exact transcript path requested by the user (default: repo-local transcripts)
OUT_FILE = Path(os.environ.get("TRANSCRIPT_FILE", str(BASE_DIR / "transcripts" / "transcript.txt")))
OUT_FILE.parent.mkdir(parents=True, exist_ok=True)

# اختر: "api" (افتراضي للأجهزة الضعيفة) أو "local" (يحتاج موارد أكبر)
BACKEND = os.environ.get("TRANSCRIBE_BACKEND", "api").lower()

# ---------------------------------------------------------------------------
# OpenAI API (default)
# ---------------------------------------------------------------------------
API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
if BACKEND == "api" and not API_KEY:
    print("ERROR: OPENAI_API_KEY is not set. Add it to .env or export it.")
    sys.exit(1)

model = None
if BACKEND == "local":
    try:
        from faster_whisper import WhisperModel  # type: ignore[import]
    except ImportError:
        print("ERROR: faster-whisper is not installed. Use BACKEND=api or install it.")
        sys.exit(1)

    WHISPER_DEVICE = os.environ.get("WHISPER_DEVICE", "cpu")
    WHISPER_COMPUTE = os.environ.get("WHISPER_COMPUTE", "int8")

    def _load_model():
        compute = WHISPER_COMPUTE
        tried = [compute]
        while True:
            try:
                return WhisperModel("small", device=WHISPER_DEVICE, compute_type=compute)
            except ValueError:
                if compute == "int8":
                    compute = "float16"
                elif compute == "float16":
                    compute = "int8_float16"
                else:
                    raise
                if compute in tried:
                    raise
                tried.append(compute)
                print(f"[WARN] compute_type '{tried[-2]}' not supported; retrying with '{compute}'...")

    model = _load_model()


# ---------------------------------------------------------------------------
# Audio monitor detection
# ---------------------------------------------------------------------------
def find_monitor() -> str:
    override = os.environ.get("AUDIO_MONITOR", "").strip()
    if override:
        return override
    try:
        result = subprocess.run(
            ["pactl", "list", "short", "sources"],
            capture_output=True,
            text=True,
            check=True,
        )
        for line in result.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and "monitor" in parts[1].lower():
                return parts[1]
    except Exception as exc:
        print(f"[WARN] pactl failed ({exc}); pw-record will use its default source.")
    return ""

MONITOR = find_monitor()

# ---------------------------------------------------------------------------
# Recording
# ---------------------------------------------------------------------------
def record_segment(out_path: Path, seconds: int) -> None:
    cmd = [
        "timeout", str(seconds),
        "pw-record",
        "--rate", "48000",
        "--channels", "2",
        "--format", "s24",
    ]
    if MONITOR:
        cmd += ["--target", MONITOR]
    cmd.append(str(out_path))

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode not in (0, 124):
        raise subprocess.CalledProcessError(proc.returncode, cmd, proc.stderr)

# ---------------------------------------------------------------------------
# Transcription (Local)
# ---------------------------------------------------------------------------
# دالة لتحويل كلمة إنجليزية إلى أحرف عربية
def transliterate_english_to_arabic(word):
    mapping = {
        'a': 'ا', 'b': 'ب', 'c': 'ك', 'd': 'د', 'e': 'ي', 'f': 'ف', 'g': 'ج',
        'h': 'ه', 'i': 'ي', 'j': 'ج', 'k': 'ك', 'l': 'ل', 'm': 'م', 'n': 'ن',
        'o': 'و', 'p': 'ب', 'q': 'ق', 'r': 'ر', 's': 'س', 't': 'ت', 'u': 'و',
        'v': 'ف', 'w': 'و', 'x': 'كس', 'y': 'ي', 'z': 'ز',
        'A': 'ا', 'B': 'ب', 'C': 'ك', 'D': 'د', 'E': 'ي', 'F': 'ف', 'G': 'ج',
        'H': 'ه', 'I': 'ي', 'J': 'ج', 'K': 'ك', 'L': 'ل', 'M': 'م', 'N': 'ن',
        'O': 'و', 'P': 'ب', 'Q': 'ق', 'R': 'ر', 'S': 'س', 'T': 'ت', 'U': 'و',
        'V': 'ف', 'W': 'و', 'X': 'كس', 'Y': 'ي', 'Z': 'ز'
    }
    return ''.join(mapping.get(c, c) for c in word)

def process_mixed_text(text):
    # استبدل كل كلمة إنجليزية بترجمة عربية
    return re.sub(r'\b[a-zA-Z]+\b', lambda m: transliterate_english_to_arabic(m.group()), text)

def _build_smart_prompt() -> str:
    """
    مصطلحات تلقين ذكي تُحسّن التعرف على المزيج عربي+إنجليزي وخاصة المصطلحات البرمجية.
    الفكرة: نعطي أمثلة إنجليزية مكتوبة بشكل صحيح + جمل عربية بلهجات شائعة.
    """
    eng_terms = [
        "the first non-repeating character", "character", "index", "frequency",
        "integer", "array", "string", "performance", "time complexity",
        "memory", "pointer", "iteration", "loop", "stack", "queue", "hashmap",
        "binary search", "algorithm", "edge case", "test case"
    ]
    ar_dialects = [
        "تمام،", "طيب،", "يعني،", "شنو؟", "خلاص", "طيب شغلنا كذا",
        "من الماب ايش؟", "بعدها الخطوة",
        "باللهجة المصرية: طب نعمل إيه،", "باللهجة السورية: يعني شو،", "بالالجية: شنو المطلوب؟"
    ]
    prompt = (
        "Use Arabic as the main language but expect mixed English programming terms.\n"
        "Examples of English terms (write them exactly as shown):\n"
        f"{'; '.join(eng_terms)}.\n\n"
        "Arabic/dialect cues (the conversation may include Egyptian, Levantine, Gulf):\n"
        f"{' '.join(ar_dialects)}\n\n"
        "When you hear one of the English programming terms, output it in its canonical English form.\n"
        "Otherwise transcribe in Arabic (preserve dialect words)."
    )
    return prompt

def transcribe_file(wav_path: Path) -> str:
    """
    Transcribe the WAV segment using either local faster-whisper or the OpenAI API.
    Uses a smart prompt to bias the recognizer to produce correct English programming terms.
    """
    smart_prompt = _build_smart_prompt()

    if BACKEND == "local" and model is not None:
        # faster-whisper local transcription with initial_prompt to improve mixed-language accuracy
        beam = int(os.environ.get("BEAM_SIZE", "5"))
        try:
            segments, _ = model.transcribe(
                str(wav_path),
                initial_prompt=smart_prompt,
                language="ar",        # Arabic primary but prompt contains English canonical forms
                vad_filter=True,
                beam_size=beam
            )
            text = " ".join(seg.text.strip() for seg in segments).strip()
            return text
        except Exception as exc:
            return f"[TRANSCRIBE ERROR] {exc}"

    # API mode (default)
    url = "https://api.openai.com/v1/audio/transcriptions"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    with open(wav_path, "rb") as fh:
        data = {
            "model": os.environ.get("TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe"),
            # نُضمّن prompt إن كان مدعوماً لتحسين نتائج المزيج
            "prompt": smart_prompt
        }
        try:
            response = requests.post(
                url,
                headers=headers,
                files={"file": (wav_path.name, fh, "audio/wav")},
                data=data,
                timeout=180
            )
        except Exception as exc:
            return f"[TRANSCRIBE ERROR] {exc}"

    if response.status_code == 200:
        return response.json().get("text", "").strip()
    return f"[API ERROR {response.status_code}] {response.text.strip()}"

# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------
def main() -> None:
    print("\n" + "=" * 60)
    print("  Real-time Desktop Transcription (LOCAL GPU/CPU)")
    print(f"  Monitor        : {MONITOR or '(auto)'}")
    print(f"  Segment length : {SEG_SEC}s")
    print(f"  Transcript file: {OUT_FILE}")
    print("  Press Ctrl+C to stop.")
    print("=" * 60 + "\n")

    idx = 0
    try:
        while True:
            wav_path = OUT_DIR / f"seg_{idx:06d}.wav"
            ts_label = datetime.now().strftime("%H:%M:%S")

            print(f"[{ts_label}] Recording segment {idx} ...", end="\r", flush=True)
            try:
                record_segment(wav_path, SEG_SEC)
            except Exception as exc:
                print(f"[{ts_label}] [REC ERROR] {exc}")
                time.sleep(0.5)
                idx += 1
                continue

            try:
                size = wav_path.stat().st_size
            except FileNotFoundError:
                idx += 1
                continue

            # تخطي الملفات الفارغة أو شبه الفارغة
            if size < 1000:
                wav_path.unlink(missing_ok=True)
                idx += 1
                continue

            try:
                text = transcribe_file(wav_path)
            except Exception as exc:
                print(f"[{ts_label}] [TRANSCRIBE ERROR] {exc}")
                text = ""
            finally:
                wav_path.unlink(missing_ok=True)

            if text:
                ts_full = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                # تنظيف الشاشة من سطر "Recording..." قبل الطباعة
                print(" " * 50, end="\r")
                line = f"[{ts_full}]  {text}"
                print(line)
                # Append to transcript with an exclusive file lock to avoid races
                try:
                    import fcntl
                    with open(OUT_FILE, "a", encoding="utf-8") as log:
                        fcntl.flock(log.fileno(), fcntl.LOCK_EX)
                        log.write(line + "\n")
                        log.flush()
                        fcntl.flock(log.fileno(), fcntl.LOCK_UN)
                except Exception:
                    # fallback to normal append
                    with open(OUT_FILE, "a", encoding="utf-8") as log:
                        log.write(line + "\n")

            idx += 1

    except KeyboardInterrupt:
        print(f"\n\nStopped. Transcript saved to: {OUT_FILE}")

if __name__ == "__main__":
    main()