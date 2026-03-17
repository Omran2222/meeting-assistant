````instructions
# Copilot Instructions — meeting-assistant

## 🧠 Project Overview
`meeting-assistant` is a lightweight Linux desktop utility that captures system audio via PipeWire and transcribes it in real time using OpenAI’s **Whisper** (default) or an optional local `faster-whisper` backend.

The workflow is:
1. Capture short audio chunks from the system audio monitor.
2. Send each chunk immediately to OpenAI (or local backend) for transcription.
3. Append transcribed text to a transcript file and display it in the GTK UI.

## 🏗️ Structure & Key Files
- `meeting_transcribe.py` — core recorder + transcription loop (CLI-focused).
- `app/main_window.py` — GTK desktop UI (transcript viewer + AI chat assistant).
- `app/ai_client.py` — OpenAI Chat Completions wrapper for analysis / Q&A.
- `transcripts/transcript.txt` — default output file used by the app.

## ⚙️ Required Setup
### 1) OpenAI API key (mandatory)
Create a `.env` file at the repo root (this file is gitignored):
```bash
OPENAI_API_KEY="sk-..."
```

### 2) Python environment
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3) System dependencies (PipeWire)
#### Debian / Ubuntu
```bash
sudo apt update
sudo apt install pipewire pipewire-utils pipewire-pulse pulseaudio-utils coreutils
```

#### Arch / Bazzite (Arch-based)
```bash
sudo pacman -Syu pipewire pipewire-pulse wireplumber pipewire-utils gst-plugin-pipewire
```

> ⚠️ On Bazzite, `pw-record` is provided by the `pipewire-utils` package.

## 🚀 Running the App
### Headless transcription (CLI)
```bash
source .venv/bin/activate
python meeting_transcribe.py
```

### GTK desktop UI
```bash
source .venv/bin/activate
python -m app.main_window
```

## 🛠️ Configuration Options
- `SEG_SEC` — chunk length in seconds (default `2`).
- `OUT_DIR` — directory for temporary WAV chunks (default `transcripts/`).
- `TRANSCRIPT_FILE` — path to the transcript file (default `meeting_transcribe.txt`).
- `TRANSCRIBE_BACKEND=local` — use local `faster-whisper` instead of OpenAI.
- `TRANSCRIBE_MODEL` — OpenAI transcription model (default `gpt-4o-mini-transcribe`).
- `TRANSCRIPT_CHAT_MODEL` — OpenAI chat model (default `gpt-4o-mini`).

## ✅ UI Improvements Included
- Toolbar uses standard GTK icons (no more missing emoji glyphs).
- Added a “مسح” button to clear the current transcript file and refresh the view.
- Chat view uses plain Arabic labels for better font compatibility.

## 🔧 Developer Notes
- The UI uses GTK3; the icon set depends on the system theme (e.g., `view-refresh`, `edit-clear`).
- The transcript file is watched and auto-refreshed every second.
- The chat assistant uses OpenAI’s Chat Completions endpoint via `app/ai_client.py`.

---

## 📌 Suggested Next Improvements
- Add a settings UI for selecting models, language, and file paths.
- Add unit tests for the transcription loop and AI client.
- Add optional timestamped output or per-segment debug logging.

````
