# GitHub Copilot Instructions — PhantomEar

## Running the App

```bash
# Install dependencies (venv recommended)
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Run (auto-starts PipeWire if needed)
./run.sh
# or directly:
python3 main.py

# CLI flags
python3 main.py --list-sources          # show available audio devices
python3 main.py --backend gemini        # openai | gemini | ollama
python3 main.py --language en           # ar | en | auto
python3 main.py --opacity 0.9
```

No test suite, linter config, or CI exists. Validate changes with `python3 -c "import py_compile; py_compile.compile('file.py', doraise=True)"`.

## Architecture

PhantomEar is a stealth real-time meeting AI overlay. Python 3.11+, PyQt5, runs on Linux with PipeWire/PulseAudio.

### Pipeline (each stage is a daemon thread communicating via `queue.Queue`)

```
AudioCapture.audio_queue → Transcriber.transcript_queue → AIAnalyzer.response_queue
                                                              ↓
                                              main.py polls → emits Qt signals → OverlayWindow
```

- `AudioCapture`: sounddevice callback → resamples 48kHz→16kHz → `audio_queue`
- `Transcriber`: OpenAI Whisper API (cloud) or faster-whisper (local) → `transcript_queue`
- `AIAnalyzer`: **Two-stage** — (1) classify intent via JSON prompt, (2) generate answer → `response_queue`
- `OverlayWindow`: receives updates via 6 `pyqtSignal`s, renders response/question cards
- `SessionHistory`: auto-saves Q&A to `~/.local/share/phantomear/sessions/` as JSON

### AI Backends

| Backend | Config key | Stage 1 (classify) | Stage 2 (answer) |
|---------|-----------|-------------------|------------------|
| OpenAI  | `openai_api_key` | `_classify_intent()` | `_call_openai()` |
| Gemini  | `gemini_api_key` | `_classify_intent()` | `_call_gemini()` — raw REST, no SDK |
| Ollama  | `ollama_url` | — | `_call_ollama()` |

### Config & Data Paths

- Config: `~/.config/phantomear/config.json` (migrates from legacy `~/.config/meeting-assistant/`)
- Logs: `~/.local/share/phantomear/logs/`
- Sessions: `~/.local/share/phantomear/sessions/`
- Lock file: `~/.local/share/phantomear/.lock` (single-instance via `fcntl.flock`)

## Critical Conventions

### X11 Deadlock Prevention

The overlay uses `Qt.X11BypassWindowManagerHint` for stealth. This flag **causes X11 deadlocks** when opening modal dialogs. Every dialog opened from the overlay **must** follow this pattern:

```python
def _open_settings(self):
    self.hide()
    flags = self.windowFlags()
    self.setWindowFlags(flags & ~Qt.X11BypassWindowManagerHint)
    dlg = SettingsDialog(self.config, parent=None)  # parent=None, not self
    dlg.exec_()
    self.setWindowFlags(flags)
    self.show()
```

### Threading Rules

- **NEVER** run network calls, model loading, or file I/O on the main (UI) thread.
- Worker threads communicate to UI exclusively via `pyqtSignal` — never call widget methods from threads.
- All pipeline threads are `daemon=True` so they die with the process.

### i18n — All User-Facing Strings

Never hardcode user-visible text. Always use:
```python
from i18n import get_text, is_rtl
label.setText(get_text("Key", lang))                                    # lookup
widget.setLayoutDirection(Qt.RightToLeft if is_rtl(lang) else Qt.LeftToRight)  # direction
```
Response cards use `_format_response_html()` for per-line Arabic/English direction detection.

### Hot-Swap Config Without Memory Leaks

`_apply_runtime_config()` in `main.py` distinguishes UI-only keys (`overlay_opacity`, `font_size`, `theme`, `app_language`) from backend keys. UI-only changes skip pipeline restart. Backend changes stop→reinit→restart the full pipeline. Getting this wrong causes thread/memory leaks.

### System Prompt Safety

`config.py` auto-resets the system prompt if it contains personal data markers (`cv_markers` list). Don't remove this check — it prevents leaking old user data into sessions.

### Stealth Features (all toggleable in config)

- **Process disguise:** `_set_process_name("system-helper")` — hides from ps/top
- **Anti-screenshot:** X11 properties exclude overlay from screen captures
- **Screen share evasion:** timer polls for OBS/PipeWire screen cast and auto-hides
- **Click-through mode:** `Qt.WindowTransparentForInput` flag toggle (Ctrl+Shift+T)
- **Ghost mode:** 50% opacity (Ctrl+Shift+G)
- **Panic hide:** Ctrl+Shift+H/Q or Escape — instant `self.hide()`

### Deduplication in AIAnalyzer

Input dedup uses Arabic-normalized word overlap ≥80%, substring match, and exact match. Output dedup skips if AI response matches a previous one. Noise filter rejects chunks < 8 chars, greetings, and filler words. Context window holds last 5 exchanges; cleared on user action or settings change.

### Widget Cleanup

Cap response/question cards at 50. Remove excess with `card.deleteLater()`. This prevents unbounded memory growth during long sessions.

## Flatpak Packaging

App ID: `io.github.amarty2030.PhantomEar`. Manifest, desktop entry, and AppStream metadata are in `flatpak/`. Runtime: `org.freedesktop.Platform//23.08` with Python 3.11 SDK extension. Permissions include Wayland + X11, PulseAudio, and network access.
