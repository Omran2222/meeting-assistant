import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from repo root if present
ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"

def _load():
    # Ensure environment vars from .env are loaded
    load_dotenv(dotenv_path=str(ENV_PATH), override=False)
    cfg = {
        "OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY", "").strip(),
        "TRANSCRIPT_FILE": os.environ.get("TRANSCRIPT_FILE", str(ROOT / "transcripts" / "transcript.txt")),
        "TRANSCRIBE_BACKEND": os.environ.get("TRANSCRIBE_BACKEND", "api"),
        "TRANSCRIBE_MODEL": os.environ.get("TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe"),
        "TRANSCRIPT_CHAT_MODEL": os.environ.get("TRANSCRIPT_CHAT_MODEL", "gpt-4o-mini"),
    }
    return cfg


_CFG = _load()


def reload():
    global _CFG, OPENAI_API_KEY, TRANSCRIPT_FILE, TRANSCRIBE_BACKEND, TRANSCRIBE_MODEL, TRANSCRIPT_CHAT_MODEL
    load_dotenv(dotenv_path=str(ENV_PATH), override=True)
    _CFG = _load()
    OPENAI_API_KEY = _CFG.get("OPENAI_API_KEY", "")
    TRANSCRIPT_FILE = Path(_CFG.get("TRANSCRIPT_FILE"))
    TRANSCRIBE_BACKEND = _CFG.get("TRANSCRIBE_BACKEND", "api")
    TRANSCRIBE_MODEL = _CFG.get("TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe")
    TRANSCRIPT_CHAT_MODEL = _CFG.get("TRANSCRIPT_CHAT_MODEL", "gpt-4o-mini")


def set_api_key(key: str):
    # write or update OPENAI_API_KEY in .env
    key = (key or "").strip()
    lines = []
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    found = False
    for i, ln in enumerate(lines):
        if ln.strip().startswith("OPENAI_API_KEY="):
            lines[i] = f'OPENAI_API_KEY="{key}"'
            found = True
            break
    if not found:
        lines.append(f'OPENAI_API_KEY="{key}"')
    ENV_PATH.write_text("\n".join(lines), encoding="utf-8")
    # reload into environment and module cache
    reload()


# Module-level variables for easy import
OPENAI_API_KEY = _CFG.get("OPENAI_API_KEY", "")
TRANSCRIPT_FILE = Path(_CFG.get("TRANSCRIPT_FILE"))
TRANSCRIBE_BACKEND = _CFG.get("TRANSCRIBE_BACKEND", "api")
TRANSCRIBE_MODEL = _CFG.get("TRANSCRIBE_MODEL", "gpt-4o-mini-transcribe")
TRANSCRIPT_CHAT_MODEL = _CFG.get("TRANSCRIPT_CHAT_MODEL", "gpt-4o-mini")

