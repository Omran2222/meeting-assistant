"""
Session History Manager — Meeting AI
Saves and loads session transcripts/responses to local JSON files.
Each session is stored as a timestamped JSON file in ~/.local/share/meeting-assistant/sessions/.
"""
import os
import json
import time
import logging
from typing import List, Dict, Optional

# ──────── Constants ────────
SESSIONS_DIR: str = os.path.expanduser("~/.local/share/meeting-assistant/sessions")

# ──────── Logger ────────
LOG_DIR: str = os.path.expanduser("~/.local/share/meeting-assistant/logs")
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger("session_history")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    _fh = logging.FileHandler(os.path.join(LOG_DIR, "session_history.log"), mode="w", encoding="utf-8")
    _fh.setLevel(logging.DEBUG)
    _fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(_fh)


class SessionHistory:
    """
    Manages session recording and persistence.

    Each session contains a list of entries (transcript + AI response).
    Sessions are auto-saved to disk as JSON files after every new entry.
    """

    def __init__(self) -> None:
        """Initialize a new session with a unique timestamp-based ID."""
        os.makedirs(SESSIONS_DIR, exist_ok=True)
        self._session_id: str = time.strftime("%Y%m%d_%H%M%S")
        self._entries: List[Dict[str, str]] = []
        self._file_path: str = os.path.join(SESSIONS_DIR, f"session_{self._session_id}.json")
        logger.info(f"New session started: {self._session_id}")

    @property
    def session_id(self) -> str:
        """Return the current session's unique identifier."""
        return self._session_id

    @property
    def entries(self) -> List[Dict[str, str]]:
        """Return all entries in the current session."""
        return self._entries.copy()

    def add_entry(self, transcript: str, response: str) -> None:
        """
        Add a new transcript/response pair to the current session and auto-save.

        Args:
            transcript: The transcribed speech text.
            response: The AI-generated response.
        """
        entry = {
            "transcript": transcript,
            "response": response,
            "timestamp": time.strftime("%H:%M:%S"),
        }
        self._entries.append(entry)
        self._save()
        logger.debug(f"Entry added ({len(self._entries)} total): {response[:50]}...")

    def _save(self) -> None:
        """Persist the current session to a JSON file on disk."""
        try:
            data = {
                "session_id": self._session_id,
                "date": time.strftime("%Y-%m-%d"),
                "entries": self._entries,
            }
            with open(self._file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to save session: {e}")

    def clear(self) -> None:
        """Clear all entries from the current session and update the file."""
        self._entries.clear()
        self._save()
        logger.info("Session cleared")

    @staticmethod
    def list_sessions() -> List[Dict[str, str]]:
        """
        List all saved sessions with their metadata.

        Returns:
            A list of dicts with keys: 'file', 'session_id', 'date', 'entry_count'.
        """
        os.makedirs(SESSIONS_DIR, exist_ok=True)
        sessions = []
        for fname in sorted(os.listdir(SESSIONS_DIR), reverse=True):
            if not fname.endswith(".json"):
                continue
            fpath = os.path.join(SESSIONS_DIR, fname)
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                sessions.append({
                    "file": fname,
                    "session_id": data.get("session_id", "unknown"),
                    "date": data.get("date", "unknown"),
                    "entry_count": len(data.get("entries", [])),
                })
            except Exception:
                continue
        return sessions

    @staticmethod
    def load_session(filename: str) -> Optional[List[Dict[str, str]]]:
        """
        Load entries from a previously saved session file.

        Args:
            filename: The session JSON filename (not full path).

        Returns:
            List of entry dicts, or None if loading fails.
        """
        fpath = os.path.join(SESSIONS_DIR, filename)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("entries", [])
        except Exception as e:
            logger.error(f"Failed to load session '{filename}': {e}")
            return None

    def get_full_text(self) -> str:
        """
        Return all entries formatted as copyable plain text.

        Returns:
            A multi-line string with all Q&A pairs from the current session.
        """
        lines = []
        for i, entry in enumerate(self._entries, 1):
            lines.append(f"─── [{entry['timestamp']}] ───")
            if entry.get("transcript"):
                lines.append(f"🎤 {entry['transcript']}")
            lines.append(f"💡 {entry['response']}")
            lines.append("")
        return "\n".join(lines)
