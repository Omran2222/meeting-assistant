#!/usr/bin/env python3
"""
PhantomEar — Stealth Meeting AI Assistant
Captures audio, transcribes speech, generates AI answers in a ghost overlay.
Undetectable. Arabic + English. Real-time.
"""
import sys
import os
import threading
import time
import signal
import logging
import ctypes
import ctypes.util
import fcntl
import atexit

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer, Qt

from config import load_config, save_config, CONFIG_PATH
from audio_capture import AudioCapture
from transcriber import Transcriber
from ai_analyzer import AIAnalyzer
from overlay_ui import OverlayWindow
from settings_dialog import FirstRunDialog

# ──────── Logger (stealth path) ────────
LOG_DIR = os.path.expanduser("~/.local/share/phantomear/logs")
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger("phantomear")
logger.setLevel(logging.DEBUG)
_fh = logging.FileHandler(os.path.join(LOG_DIR, "main.log"), mode="w", encoding="utf-8")
_fh.setLevel(logging.DEBUG)
_fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S"))
logger.addHandler(_fh)
_ch = logging.StreamHandler()
_ch.setLevel(logging.INFO)
_ch.setFormatter(logging.Formatter("[PE] %(message)s"))
logger.addHandler(_ch)

# ──────── Single Instance Lock ────────
LOCK_PATH = os.path.expanduser("~/.local/share/phantomear/.lock")
_lock_file = None


def _is_pid_alive(pid: int) -> bool:
    """Check if a process with the given PID is still running."""
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ProcessLookupError):
        return False


def _acquire_single_instance() -> bool:
    """
    Acquire an exclusive file lock to enforce single-instance execution.
    If a stale lock exists (dead PID), reclaims it automatically.
    """
    global _lock_file
    os.makedirs(os.path.dirname(LOCK_PATH), exist_ok=True)

    # Check for stale lock from a crashed process
    if os.path.exists(LOCK_PATH):
        try:
            with open(LOCK_PATH, "r") as f:
                old_pid = int(f.read().strip())
            if not _is_pid_alive(old_pid):
                logger.info(f"Removing stale lock from dead PID {old_pid}")
                os.remove(LOCK_PATH)
        except (ValueError, OSError):
            os.remove(LOCK_PATH)

    try:
        _lock_file = open(LOCK_PATH, "w")
        fcntl.flock(_lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        _lock_file.write(str(os.getpid()))
        _lock_file.flush()
        atexit.register(_release_lock)
        logger.info(f"Single-instance lock acquired (PID {os.getpid()})")
        return True
    except (OSError, IOError):
        logger.warning("Another instance is already running — exiting.")
        return False


def _release_lock():
    """Release the single-instance lock file."""
    global _lock_file
    try:
        if _lock_file:
            fcntl.flock(_lock_file.fileno(), fcntl.LOCK_UN)
            _lock_file.close()
            _lock_file = None
        if os.path.exists(LOCK_PATH):
            os.remove(LOCK_PATH)
    except Exception:
        pass


def _set_process_name(name="system-helper"):
    """Set process name to a generic system name for stealth."""
    try:
        libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
        libc.prctl(15, name.encode(), 0, 0, 0)
    except Exception:
        pass
    try:
        import setproctitle
        setproctitle.setproctitle(name)
    except ImportError:
        pass


class PhantomEar:
    """
    PhantomEar — Main application controller.
    Owns and orchestrates all components: AudioCapture, Transcriber, AIAnalyzer, OverlayWindow.
    Manages the audio→transcription→AI pipeline lifecycle with maximum stealth.
    """

    def __init__(self) -> None:
        """Initialize config and set all component references to None."""
        self.config = load_config()
        self.audio = None
        self.transcriber = None
        self.analyzer = None
        self.window = None
        self._running = False
        self._pipeline_thread = None

    def _check_api_key(self) -> bool:
        """
        Verify that an OpenAI API key is available if the OpenAI backend is selected.
        Falls back to OPENAI_API_KEY environment variable if not in config.

        Returns:
            True if a key is available or not needed (Ollama), False otherwise.
        """
        if self.config.get("ai_backend") == "openai":
            key = self.config.get("openai_api_key", "")
            if not key:
                env_key = os.environ.get("OPENAI_API_KEY", "")
                if env_key:
                    self.config["openai_api_key"] = env_key
                    save_config(self.config)
                    return True
                return False
        return True

    def _init_components(self) -> None:
        """Create fresh AudioCapture, Transcriber, and AIAnalyzer instances from config."""
        logger.info("Initializing components...")
        logger.info(f"Config: audio_source={self.config.get('audio_source')}, stt_backend={self.config.get('stt_backend')}, ai_backend={self.config.get('ai_backend')}")
        self.audio = AudioCapture(
            source=self.config.get("audio_source", "auto"),
            chunk_duration=self.config.get("chunk_duration", 5),
        )
        self.transcriber = Transcriber(self.config)
        self.analyzer = AIAnalyzer(self.config)
        logger.info("All components initialized")

    def _load_model_async(self) -> None:
        """Load the STT model in a background thread to avoid blocking the UI."""
        self.window.model_loading.emit(True)

        def _load():
            try:
                self.transcriber.load_model()
                self.window.status_update.emit("✓ Ready")
            except Exception as e:
                self.window.status_update.emit(f"⚠ {str(e)[:50]}")
            finally:
                self.window.model_loading.emit(False)

        threading.Thread(target=_load, daemon=True).start()

    def _start_pipeline(self) -> None:
        """Start audio capture, transcription, and AI analysis in background threads."""
        if self._running:
            return
        self._running = True
        logger.info("Starting audio pipeline...")

        try:
            self.audio.start()
            self.window.status_update.emit("🎤 Listening…")
            logger.info("Audio capture started successfully")
        except Exception as e:
            logger.error(f"Audio capture failed: {e}")
            self.window.status_update.emit(f"⚠ {str(e)[:60]}")
            self._running = False
            return

        self.transcriber.start_processing(self.audio.audio_queue)
        self.analyzer.start_processing(self.transcriber.transcript_queue)
        self._pipeline_thread = threading.Thread(target=self._poll_responses, daemon=True)
        self._pipeline_thread.start()

    def _stop_pipeline(self) -> None:
        """Gracefully stop all pipeline components (audio, transcriber, analyzer)."""
        self._running = False
        if self.audio:
            self.audio.stop()
        if self.transcriber:
            self.transcriber.stop()
        if self.analyzer:
            self.analyzer.stop()
        if self.window:
            self.window.status_update.emit("⏸ Paused")

    def _poll_responses(self) -> None:
        """Poll the analyzer response queue and emit UI signals for new results."""
        while self._running:
            try:
                response = self.analyzer.get_response(timeout=0.5)
                if response:
                    self.window.new_transcript.emit(response["input"])
                    self.window.new_response.emit(response["input"], response["response"])
                    # Emit the filtered core question + intent for the Questions tab
                    core_q = response.get("core_question", response["input"])
                    intent = response.get("intent", "question")
                    self.window.new_question.emit(core_q, intent)
            except Exception:
                time.sleep(0.5)

    def _on_listen_toggle(self) -> None:
        """Handle UI listen toggle — start or stop the pipeline accordingly."""
        if self.window.is_listening:
            self._start_pipeline()
        else:
            self._stop_pipeline()

    def _apply_runtime_config(self, new_config):
        """Apply settings changes without restarting the application if possible."""
        from i18n import get_text
        from PyQt5.QtCore import Qt
        from PyQt5.QtWidgets import QApplication

        # Find which properties actually changed to avoid massive memory leaks
        ui_only_keys = {"overlay_opacity", "font_size", "theme", "app_language", "first_run", "donation_paypal", "donation_kofi", "donation_iban"}
        changed_keys = {k for k, v in new_config.items() if self.config.get(k) != v}

        if not changed_keys:
            return

        ui_only_change = bool(changed_keys) and changed_keys.issubset(ui_only_keys)
        
        was_running = self._running
        if not ui_only_change and was_running:
            self._stop_pipeline()

        self.config.update(new_config)

        # Apply layout direction globally
        app = QApplication.instance()
        lang = self.config.get("app_language", "en")
        if app:
            app.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)

        # Re-initialize heavy components ONLY if core backend logic changed
        if not ui_only_change:
            if self.analyzer:
                self.analyzer.clear_context()
            self._init_components()
            self._load_model_async()
            if was_running:
                self._start_pipeline()
                
        if self.window:
            self.window.status_update.emit(get_text("⚙ Settings Applied", lang))

    def run(self) -> int:
        """
        Main application entry point.
        Creates QApplication, enforces single-instance, initializes all components,
        and starts the Qt event loop with stealth configuration.

        Returns:
            Exit code (0 = success).
        """
        # Disguise process name for stealth
        disguise = "system-helper" if self.config.get("process_disguise", True) else "phantomear"
        _set_process_name(disguise)

        if not _acquire_single_instance():
            print("⚠ PhantomEar is already running. Exiting.")
            return 1

        app = QApplication(sys.argv)
        # Stealth: generic app name to avoid detection in window lists
        app.setApplicationName("System Service")
        app.setApplicationDisplayName("PhantomEar")
        app.setDesktopFileName("phantomear")
        app.setQuitOnLastWindowClosed(True)

        # Set app icon
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.svg")
        if os.path.exists(icon_path):
            from PyQt5.QtGui import QIcon
            app.setWindowIcon(QIcon(icon_path))

        # Initial Language Direction
        lang = self.config.get("app_language", "en")
        app.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)

        # First-run: show terms of use overlay
        if self.config.get("first_run", True):
            dlg = FirstRunDialog(config=self.config)
            if dlg.exec_() != dlg.Accepted:
                return 0
            self.config["first_run"] = False
            save_config(self.config)

        if not self._check_api_key():
            print(f"⚠ No API key. Set OPENAI_API_KEY in .env or use --backend ollama")

        self._init_components()

        self.window = OverlayWindow(self.config)
        self.window.settings_changed.connect(self._apply_runtime_config)

        # Wire listen button
        self.window.listen_btn.clicked.disconnect()
        self.window.listen_btn.clicked.connect(lambda: (
            self.window._toggle_listening(),
            self._on_listen_toggle(),
        ))

        # Wire clear button
        original_clear = self.window.clear_responses
        def clear_all():
            original_clear()
            if self.analyzer:
                self.analyzer.clear_context()
        self.window.clear_btn.clicked.disconnect()
        self.window.clear_btn.clicked.connect(clear_all)

        self.window.show()
        self._load_model_async()

        signal.signal(signal.SIGINT, lambda *a: app.quit())
        signal.signal(signal.SIGTERM, lambda *a: app.quit())
        timer = QTimer()
        timer.timeout.connect(lambda: None)
        timer.start(200)

        exit_code = app.exec_()
        self._stop_pipeline()
        _release_lock()
        return exit_code


def main():
    import argparse
    parser = argparse.ArgumentParser(description="PhantomEar — Stealth Meeting AI")
    parser.add_argument("--list-sources", action="store_true")
    parser.add_argument("--source", type=str)
    parser.add_argument("--backend", choices=["openai", "gemini", "ollama"])
    parser.add_argument("--model", type=str)
    parser.add_argument("--language", type=str)
    parser.add_argument("--opacity", type=float)
    parser.add_argument("--stealth", action="store_true", default=True, help="Enable full stealth mode")
    args = parser.parse_args()

    if args.list_sources:
        ac = AudioCapture()
        for s in ac.list_sources():
            m = "◉" if s["is_monitor"] else "○"
            print(f"  {m} {s['name']}")
        return 0

    assistant = PhantomEar()
    if args.source:
        assistant.config["audio_source"] = args.source
    if args.backend:
        assistant.config["ai_backend"] = args.backend
    if args.model:
        assistant.config["whisper_model"] = args.model
    if args.language:
        assistant.config["language"] = args.language
    if args.opacity:
        assistant.config["overlay_opacity"] = max(0.80, min(1.0, args.opacity))
    return assistant.run()


if __name__ == "__main__":
    sys.exit(main())
