# GitHub Copilot Instructions for Meeting AI

## Project Context
Meeting AI is a smart meeting assistant written in Python using PyQt5, OpenAI Whisper, and local Ollama models. It provides real-time desktop overlay transcriptions and AI processing. The application bypasses typical Window Managers (e.g., KWin, Mutter) to serve as a floating, transparent widget and supports RTL/LTR layouts dynamically.

## Code Style and Structure
- **Clean Code & OOP (Object-Oriented Programming):** Adhere to strict Object-Oriented principles. Keep classes modular, single-responsibility, and loosely coupled.
- **Language:** Write code comments, variables, and structural logic in English. User-facing strings must NOT be hardcoded in views.
- **State Management:** Pass the `config` dictionary rather than relying on global mutable states. This ensures that state updates naturally emit signals to trigger safe UI refreshes.
- **Typing:** Use Python type hints wherever possible (e.g., `def _apply_runtime_config(self, new_config: dict) -> None:`).

## UI & PyQt5 Guidelines
- **Internationalization (i18n):** Never hardcode texts in UI elements. Always process strings through the `get_text("String", lang)` function imported from `i18n.py`.
- **RTL/LTR Support:** Respect layout direction globally. Use `QApplication.instance().setLayoutDirection(Qt.RightToLeft)` when the selected language is Arabic.
- **Main Thread / Blocking Operations:** Long-running operations like Speech-to-Text (STT), model loading, or API requests MUST run in non-blocking background threads (e.g., utilizing `QThread` and Signals). 
- **Window Management & Freezes:** Modal dialogs built on top of `Qt.X11BypassWindowManagerHint` cause X11 deadlocks on Linux. Always gracefully pause specific overlay window flags (`self.hide()`, restore flags, then `show()`) before opening modals like `SettingsDialog`.

## Performance, Memory & Cache Management
- **Hot-swapping config:** In `_apply_runtime_config`, avoid destroying and recreating heavy AI pipelines or thread workers if only cosmetic settings (like `overlay_opacity` or `app_language`) changed.
- **Memory Purging:** Clear memory gracefully (e.g., context clearing or explicit deletions) without causing segmentation faults during runtime cache flushes.
