"""
PhantomEar — Real-time Speech-to-Text Transcription Module
Cloud-first: uses OpenAI Whisper API (near-zero local resources).
Falls back to local faster-whisper if configured.
"""
import threading
import queue
import logging
import numpy as np
import time
import io
import wave
import os

# Logger setup
LOG_DIR = os.path.expanduser("~/.local/share/phantomear/logs")
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger("transcriber")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    _fh = logging.FileHandler(os.path.join(LOG_DIR, "transcriber.log"), mode="w", encoding="utf-8")
    _fh.setLevel(logging.DEBUG)
    _fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(_fh)
    _ch = logging.StreamHandler()
    _ch.setLevel(logging.INFO)
    _ch.setFormatter(logging.Formatter("[STT] %(message)s"))
    logger.addHandler(_ch)


class Transcriber:
    def __init__(self, config):
        self.config = config
        self.stt_backend = config.get("stt_backend", "openai_api")
        # For bilingual ar/en meetings, don't force a language —
        # let Whisper auto-detect per chunk for best accuracy
        self.language = config.get("language", "auto")
        if self.language in ("auto", "ar+en", "bilingual"):
            self.language = None
        self.model = None
        self.transcript_queue = queue.Queue()
        self.running = False
        self._thread = None
        self._loaded = threading.Event()
        self._openai_client = None

    # ──────── Model loading ────────

    def load_model(self):
        """Initialize the STT backend."""
        logger.info(f"Loading STT backend: {self.stt_backend}")
        if self.stt_backend == "openai_api":
            self._init_openai_client()
        else:
            self._load_local_model()

    def _init_openai_client(self):
        """Initialize OpenAI client — instant, no heavy model download."""
        import openai
        self._openai_client = openai.OpenAI(
            api_key=self.config.get("openai_api_key", "")
        )
        logger.info("✓ OpenAI Whisper API client ready")
        self._loaded.set()

    def _load_local_model(self):
        """Load local faster-whisper model. Warns if system is low-resource."""
        logger.warning("⚠ Local Whisper model uses heavy CPU/RAM. Consider using openai_api backend for cloud processing.")
        from faster_whisper import WhisperModel
        import importlib

        compute_type = "float32"
        device = "cpu"
        try:
            torch = importlib.import_module("torch")
            if torch.cuda.is_available():
                device = "cuda"
                compute_type = "float16"
        except Exception:
            pass

        model_size = self.config.get("whisper_model", "small")
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)
        self._loaded.set()

    # ──────── Audio helpers ────────

    @staticmethod
    def _numpy_to_wav_bytes(audio_data, samplerate=16000):
        """Convert numpy float32 audio to WAV bytes in memory."""
        if audio_data.dtype != np.float32:
            audio_data = audio_data.astype(np.float32)

        # Convert float32 [-1,1] to int16
        audio_int16 = np.clip(audio_data * 32767, -32768, 32767).astype(np.int16)

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)  # 16-bit
            wf.setframerate(samplerate)
            wf.writeframes(audio_int16.tobytes())
        buf.seek(0)
        return buf

    # ──────── Transcription backends ────────

    def _transcribe_openai_api(self, audio_data):
        """Send audio to OpenAI Whisper API — fast, zero local CPU."""
        if self._openai_client is None:
            return None

        wav_buf = self._numpy_to_wav_bytes(audio_data)

        try:
            kwargs = {
                "model": "whisper-1",
                "file": ("audio.wav", wav_buf, "audio/wav"),
                "response_format": "json",
                "temperature": 0.0,
                "prompt": (
                    "اجتماع أو مقابلة عمل. الكلام بالعربي بلهجات مختلفة "
                    "(مصرية، سعودية، خليجية، شامية، مغربية) "
                    "أو إنجليزي أو مزيج بينهما (code-switching). "
                    "يتضمن مصطلحات تقنية: API, thread, deployment, backend, frontend, "
                    "framework, database, algorithm, design pattern, microservices, "
                    "Docker, Kubernetes, CI/CD, REST, GraphQL, React, Python, Java, "
                    "sprint, standup, blocker, pull request, code review, deadline. "
                    "اكتب كل ما يقال بدقة تامة كما يُنطق — لا تختصر ولا تحذف ولا تصحح اللهجة."
                ),
            }
            if self.language and self.language.lower() != "auto":
                kwargs["language"] = self.language

            response = self._openai_client.audio.transcriptions.create(**kwargs)
            text = response.text.strip()
            logger.debug(f"Whisper API response: '{text[:80]}...' " if len(text) > 80 else f"Whisper API response: '{text}'")

            # Filter noise
            if not text or text in [".", "...", "[BLANK_AUDIO]", "(music)", "[Music]",
                                     "you", "You", "Thank you.", "Thanks.",
                                     "تشكر", "شكرًا", "شكرا"]:
                return None

            if len(text) < 5:
                return None

            return {
                "text": text,
                "language": self.language or "auto",
                "timestamp": time.time(),
            }
        except Exception as e:
            logger.error(f"OpenAI STT error: {e}")
            return None

    def _transcribe_local(self, audio_data):
        """Transcribe using local faster-whisper model."""
        if self.model is None:
            return None

        if audio_data.dtype != np.float32:
            audio_data = audio_data.astype(np.float32)

        if np.max(np.abs(audio_data)) < 0.01:
            return None

        try:
            segments, info = self.model.transcribe(
                audio_data,
                language=self.language,
                beam_size=3,
                best_of=3,
                vad_filter=True,
                vad_parameters=dict(
                    min_silence_duration_ms=500,
                    speech_pad_ms=200,
                ),
            )

            text_parts = []
            for segment in segments:
                text = segment.text.strip()
                if text and text not in [".", "...", "[BLANK_AUDIO]", "(music)", "[Music]"]:
                    text_parts.append(text)

            if text_parts:
                full_text = " ".join(text_parts)
                detected_lang = info.language if info else "unknown"
                return {
                    "text": full_text,
                    "language": detected_lang,
                    "timestamp": time.time(),
                }
        except Exception as e:
            print(f"Local transcription error: {e}")

        return None

    # ──────── Main transcribe dispatcher ────────

    def transcribe_chunk(self, audio_data):
        """Transcribe a single audio chunk using the configured backend."""
        if audio_data.dtype != np.float32:
            audio_data = audio_data.astype(np.float32)

        peak = float(np.max(np.abs(audio_data)))
        # Skip silent chunks (saves API calls and money)
        if peak < 0.01:
            logger.debug(f"Skipping silent chunk (peak={peak:.6f})")
            return None

        logger.debug(f"Transcribing chunk: {len(audio_data)} samples, peak={peak:.4f}, backend={self.stt_backend}")

        if self.stt_backend == "openai_api":
            return self._transcribe_openai_api(audio_data)
        else:
            return self._transcribe_local(audio_data)

    # ──────── Processing pipeline ────────

    def start_processing(self, audio_queue):
        """Start processing audio chunks from a queue."""
        self.running = True

        def _worker():
            self._loaded.wait()
            while self.running:
                try:
                    audio_chunk = audio_queue.get(timeout=1.0)
                    result = self.transcribe_chunk(audio_chunk)
                    if result:
                        logger.info(f"Transcript: '{result['text'][:60]}...'" if len(result['text']) > 60 else f"Transcript: '{result['text']}'")
                        self.transcript_queue.put(result)
                except queue.Empty:
                    continue
                except Exception as e:
                    logger.error(f"Processing error: {e}")

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop processing."""
        self.running = False
        if self._thread:
            self._thread.join(timeout=3)

    def get_transcript(self, timeout=None):
        """Get the next transcript result."""
        try:
            return self.transcript_queue.get(timeout=timeout)
        except queue.Empty:
            return None
