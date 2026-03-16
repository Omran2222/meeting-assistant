# GitHub Copilot Instructions — PhantomEar

## 1. Project Overview

PhantomEar (فانتوم إير) is a **stealth real-time desktop overlay AI assistant** for meetings and technical interviews. It captures desktop/microphone audio, transcribes speech via OpenAI Whisper (cloud API or local `faster-whisper`), classifies intent, and generates concise AI-powered answers displayed in an undetectable transparent PyQt5 overlay.

- **Language:** Python 3.11+
- **UI Framework:** PyQt5 (frameless stealth overlay with `X11BypassWindowManagerHint`)
- **AI Backends:** OpenAI API (`gpt-4o`), Google Gemini (`gemini-2.0-flash`), or local Ollama (`llama3`)
- **STT Backends:** OpenAI Whisper API (cloud) or `faster-whisper` (local)
- **Audio:** PipeWire/PulseAudio via `sounddevice` + `pactl`
- **Packaging:** Flatpak for Flathub / Bazzite Bazaar
- **Config:** `~/.config/phantomear/config.json`
- **Logs:** `~/.local/share/phantomear/logs/`
- **Session History:** `~/.local/share/phantomear/sessions/`

### Stealth Features
- **Process Disguise:** Process name set to "system-helper" in ps/top/htop
- **Anti-Screenshot:** X11 property to exclude from screen captures
- **Screen Share Evasion:** Auto-hides when screen sharing/recording detected
- **Click-Through Mode:** Ctrl+Shift+T toggles mouse passthrough
- **Ghost Mode:** Ctrl+Shift+G sets 50% opacity for near-invisibility
- **Panic Key:** Ctrl+Shift+H/Q or Escape for instant hide
- **WM Class Disguise:** Window class set to generic "system_widget"
- **No Taskbar Entry:** Qt.Tool flag hides from Alt+Tab and taskbar

## 2. Architecture & Module Map

```
main.py              → App entry point, single-instance lock, orchestrates all components
├── config.py        → Load/save JSON config, env defaults, system prompt
├── audio_capture.py → PipeWire/PulseAudio smart audio source detection & capture
├── transcriber.py   → Speech-to-text (OpenAI Whisper API or local faster-whisper)
├── ai_analyzer.py   → Two-stage AI pipeline: classify intent → generate answer
├── overlay_ui.py    → Frameless transparent overlay (PyQt5), response cards, shortcuts
├── settings_dialog.py → Tabbed settings dialog + FirstRunDialog (terms of use)
├── session_history.py → Persistent session logging (JSON files, copy support)
├── i18n.py          → Internationalization (Arabic/English) via get_text()
└── flatpak/         → Flatpak manifest, desktop entry, AppStream metadata
```

### Data Flow (Pipeline)
```
Microphone/Desktop Audio
  → AudioCapture (sounddevice callback → audio_queue)
    → Transcriber (audio_queue → transcript_queue)
      → AIAnalyzer (transcript_queue → response_queue)
        → OverlayWindow (response cards via Qt signals)
          → SessionHistory (auto-saved after each AI response)
```

Each stage runs in its own **daemon thread**. Communication is via `queue.Queue` instances. The UI thread receives updates via **PyQt5 signals** only — never call UI methods from worker threads.

## 3. Code Style & Conventions

### OOP & Clean Code
- **Single Responsibility:** Each class owns one concern (audio, transcription, AI, UI).
- **Loose Coupling:** Components communicate via queues and signals, not direct method calls.
- **Config-driven:** Pass the `config: dict` to components instead of global state.

### Naming & Language
- Code comments, variable names, docstrings → **English**
- User-facing strings → **Never hardcoded**. Use `get_text("Key", lang)` from `i18n.py`.
- Classes: `PascalCase` — Functions/methods: `snake_case` — Constants: `UPPER_SNAKE_CASE`
- Private methods: prefix with `_` (e.g., `_start_pipeline`)

### Type Hints
Use Python type hints on all function signatures:
```python
def _apply_runtime_config(self, new_config: dict) -> None:
```

## 4. UI & PyQt5 Rules

### Window Flags (Critical)
The overlay uses `Qt.X11BypassWindowManagerHint` for stealth. This flag **causes X11 deadlocks** when opening modal dialogs. Always follow this pattern:
```python
def _open_settings(self):
    self.hide()
    flags = self.windowFlags()
    self.setWindowFlags(flags & ~Qt.X11BypassWindowManagerHint)
    dlg = SettingsDialog(self.config, parent=None)
    dlg.exec_()
    self.setWindowFlags(flags)
    self.show()
```

### Internationalization (i18n)

### Dual-Tab Overlay Layout
The overlay uses a `QTabWidget` (`#mainTabs`) with two tabs:
- **💡 الإجابات (Answers):** Shows AI-generated response cards (`ResponseCard`). Each card has a transcript, AI response, and copy button.
- **🎤 الأسئلة (Questions):** Shows filtered interviewer questions (`QuestionCard`). Each card has an intent badge (❓/💻/🤝) and the extracted core question.

The `new_question` signal carries `(core_question, intent)` from Stage-1 classification. Both tabs have independent scroll areas and card lists (`_cards` / `_question_cards`).
- Import: `from i18n import get_text, is_rtl`
- Usage: `label.setText(get_text("Settings", lang))`
- RTL: `app.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)`
- Per-line direction in response cards uses `_format_response_html()` for mixed Arabic/English text.

### Threading & Main Thread
- **NEVER** run network calls, model loading, or file I/O on the main (UI) thread.
- Use `threading.Thread(daemon=True)` for pipeline workers.
- Emit Qt signals from worker threads to update UI safely.
- `model_loading` signal disables the listen button during load.

## 5. AI Pipeline Details

### Two-Stage AI Pipeline (`ai_analyzer.py`)
1. **Stage 1 — Intent Classification** (`_classify_intent`): Extracts the core question from noisy transcript, classifies intent (question/code/behavioral/noise). Returns JSON. Works with OpenAI or Gemini.
2. **Stage 2 — Answer Generation** (`_call_openai` / `_call_gemini` / `_call_ollama`): Sends clean core question + conversation context to the model with the system prompt. Returns structured Arabic answer.

### Gemini Backend
Uses the REST API directly via `requests` (no SDK dependency). The `_gemini_chat()` helper sends single-turn chats to `generativelanguage.googleapis.com/v1beta`. Config keys: `gemini_api_key`, `gemini_model`.

### Deduplication
- Input dedup: word overlap ≥80%, substring containment, exact match
- Output dedup: skip if AI response matches previous response
- Noise filter: skip greetings, filler words, and chunks < 8 characters

### Context Window
- Last 5 exchanges stored in `self._context`
- Cleared on explicit user action (`clear_context()`) or settings change

## 6. Audio Capture (`audio_capture.py`)

### Source Selection Priority
1. PipeWire monitor source (captures ALL desktop audio including meeting apps)
2. Hardware microphone
3. Any available `sounddevice` input
4. System default device

### Resampling
Devices may run at 48kHz; Whisper needs 16kHz. Linear interpolation resampling is applied in the callback via `_resample()`.

## 7. Configuration (`config.py`)

- Defaults from environment variables (`.env`) merged with `DEFAULT_CONFIG`
- Saved to `~/.config/phantomear/config.json`
- `load_config()` merges saved config with defaults (new keys auto-added)
- `save_config()` writes JSON with `ensure_ascii=False` for Arabic support

## 8. Single-Instance Mechanism

The app uses `fcntl.flock()` on a lock file (`~/.local/share/phantomear/.lock`) to prevent duplicate instances. The lock auto-releases when the process dies — no stale PID files. The global `_lock_file` handle must remain open for the lock's lifetime.

```python
# In main.py — called once in run()
if not _acquire_single_instance():
    print("⚠ PhantomEar is already running.")
    return 1
```

## 9. Session History (`session_history.py`)

Sessions are auto-saved as JSON in `~/.local/share/phantomear/sessions/`. Each session file contains all Q&A pairs from a single app run.

- `SessionHistory.add_entry(transcript, response)` — append and auto-save
- `SessionHistory.list_sessions()` — list all saved sessions (newest first)
- `SessionHistory.load_session(path)` — load a specific session file
- `SessionHistory.get_full_text()` — get the entire current session as copyable text

The overlay has a **📂 History** button that opens a session browser dialog, and a **📋 Copy All** button for the current session.

## 10. Performance Guidelines

### Hot-Swapping Config
In `_apply_runtime_config()`, only recreate heavy AI/audio pipelines when backend settings change. UI-only changes (`overlay_opacity`, `font_size`, `theme`, `app_language`) skip pipeline restart.

### Memory
- Clear AI context explicitly — don't let it grow unbounded
- Cap response cards at 50 in the overlay
- Use `deleteLater()` for Qt widget cleanup

## 11. Flatpak Packaging

- App ID: `io.github.amarty2030.PhantomEar`
- Runtime: `org.freedesktop.Platform//23.08` + Python 3.11 SDK extension
- All Python deps installed from pre-downloaded wheels (offline build)
- Permissions: Wayland + X11 fallback, PulseAudio, network, config/data dirs
- Desktop entry and AppStream metadata in `flatpak/`

## 12. File Inventory

| File | Purpose |
|------|---------|
| `main.py` | Entry point, `PhantomEar` class, single-instance lock, pipeline orchestration |
| `config.py` | Config load/save, defaults, system prompt |
| `audio_capture.py` | `AudioCapture` — PipeWire source detection + sounddevice streaming |
| `transcriber.py` | `Transcriber` — Whisper API or local faster-whisper, Arabic dialect prompts |
| `ai_analyzer.py` | `AIAnalyzer` — Two-stage classify→answer pipeline with dedup |
| `overlay_ui.py` | `OverlayWindow` — Frameless overlay, `ResponseCard`, copy, history, shortcuts |
| `settings_dialog.py` | `SettingsDialog` + `FirstRunDialog` — Tabbed config UI |
| `session_history.py` | `SessionHistory` — Persistent JSON session logging with copy support |
| `i18n.py` | `get_text()`, `is_rtl()` — Translation dictionaries |
| `run.sh` | Bash launcher (activates venv, ensures PipeWire) |
| `requirements.txt` | Python dependencies |
| `flatpak/` | Flatpak manifest, desktop entry, AppStream metainfo |
| `assets/icon.svg` | Application icon (SVG) |
