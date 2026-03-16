"""
PhantomEar — Settings Dialog
Tabbed configuration dialog saved locally to ~/.config/phantomear/config.json
"""
import subprocess
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QWidget,
    QLabel, QLineEdit, QPushButton, QComboBox, QSlider,
    QTextEdit, QSpinBox, QFormLayout, QGroupBox, QMessageBox,
    QScrollArea, QFrame, QCheckBox, QSizePolicy,
)
from PyQt5.QtCore import Qt, QUrl, QTimer
from PyQt5.QtGui import QFont, QDesktopServices, QClipboard

from config import save_config
from i18n import get_text, is_rtl


# ─────────────────────────── helpers ───────────────────────────

def _btn(text, color="#2d6ed2", hover="#3782eb", min_w=120, parent=None):
    """Create a styled QPushButton with custom colors and minimum width."""
    b = QPushButton(text, parent)
    b.setMinimumWidth(min_w)
    b.setStyleSheet(f"""
        QPushButton {{
            background-color: {color};
            color: white;
            border: none;
            border-radius: 7px;
            padding: 8px 18px;
            font-size: 13px;
            font-weight: bold;
        }}
        QPushButton:hover {{ background-color: {hover}; }}
        QPushButton:pressed {{ background-color: #1a4a9a; }}
        QPushButton:disabled {{ background-color: #3a3a4a; color: #666; }}
    """)
    return b


def _section(title: str, lang: str = "en") -> QLabel:
    """Create a styled section header QLabel with proper RTL/LTR alignment."""
    lbl = QLabel(get_text(title, lang))
    lbl.setStyleSheet(
        "color:#8ab4f8;font-size:12px;font-weight:bold;"
        "border-bottom:1px solid #3a3a4a;padding-bottom:4px;margin-top:8px;"
    )
    lbl.setLayoutDirection(Qt.RightToLeft if is_rtl(lang) else Qt.LeftToRight)
    lbl.setAlignment(Qt.AlignRight if is_rtl(lang) else Qt.AlignLeft)
    return lbl


DIALOG_STYLE = """
QDialog {
    background-color: #16161a;
    color: #e0e0e8;
}
QTabWidget::pane {
    border: 1px solid #2e2e3a;
    background-color: #1a1a22;
    border-radius: 8px;
}
QTabBar::tab {
    background-color: #1e1e28;
    color: #9090a8;
    border: 1px solid #2a2a38;
    border-bottom: none;
    padding: 8px 18px;
    font-size: 13px;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    min-width: 80px;
}
QTabBar::tab:selected {
    background-color: #1a1a22;
    color: #e0e0f0;
    border-bottom: 2px solid #4a90e2;
}
QTabBar::tab:hover:!selected { background-color: #252535; }
QLabel {
    color: #c8c8dc;
    font-size: 13px;
}
QLineEdit, QTextEdit, QComboBox, QSpinBox {
    background-color: #22222e;
    color: #dde0f0;
    border: 1px solid #3a3a50;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    selection-background-color: #3a5a9a;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #4a90e2;
}
QComboBox QAbstractItemView {
    background-color: #22222e;
    color: #dde0f0;
    selection-background-color: #3a5a9a;
    border: 1px solid #3a3a50;
}
QGroupBox {
    color: #8ab4f8;
    border: 1px solid #2e2e3a;
    border-radius: 8px;
    margin-top: 10px;
    padding: 10px;
    font-size: 13px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
QSlider::groove:horizontal {
    background: #303048;
    height: 6px;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #4a90e2;
    width: 18px;
    height: 18px;
    margin: -6px 0;
    border-radius: 9px;
}
QScrollBar:vertical {
    background: #1a1a22;
    width: 8px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #3a3a5a;
    border-radius: 4px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QCheckBox { color: #c8c8dc; font-size: 13px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border: 1px solid #3a3a50; border-radius: 4px;
    background: #22222e;
}
QCheckBox::indicator:checked { background: #4a90e2; border-color: #4a90e2; }
"""

TERMS_TEXT = """
سياسة الاستخدام وإخلاء المسؤولية — PhantomEar (فانتوم إير)
──────────────────────────────────

١. الغرض من التطبيق
هذا التطبيق ("PhantomEar") أداة تقنية مساعدة تهدف إلى مساعدة المستخدم على فهم وتنظيم المحتوى التقني الوارد أثناء الاجتماعات.

٢. مسؤولية المستخدم
يتحمّل المستخدم وحده المسؤولية الكاملة — القانونية والأخلاقية والمهنية — عن أي طريقة يستخدم بها هذا التطبيق. يشمل ذلك على سبيل المثال لا الحصر:
  • استخدام التطبيق في مقابلات العمل أو الاختبارات أو أي سياق تنافسي.
  • انتهاك قواعد وسياسات أي شركة أو جهة أو منصة.
  • أي ضرر مباشر أو غير مباشر ينجم عن الاعتماد على مخرجات التطبيق.

٣. إخلاء مسؤولية المطوّر
المطوّر غير مسؤول بأي شكل من الأشكال عن:
  • أي استخدام غير نزيه أو مخالف للأخلاقيات.
  • دقة أو صحة أي معلومة تقنية تُولَّد بواسطة نماذج الذكاء الاصطناعي.
  • أي قرار يتخذه المستخدم بناءً على مخرجات التطبيق.
  • أي ضياع لبيانات، أو خسارة مالية، أو ضرر قانوني.

٤. الخصوصية والبيانات
  • لا يُرسَل أي صوت أو نص إلى خوادم المطوّر. جميع البيانات تذهب مباشرةً إلى مزوّد الذكاء الاصطناعي الذي يختاره المستخدم (OpenAI / Gemini / Ollama).
  • مفاتيح API تُحفظ محلياً فقط على جهاز المستخدم.

٥. ترخيص الاستخدام الشخصي
هذا البرنامج مخصص للاستخدام الشخصي. إعادة التوزيع أو البيع تستلزم إذناً صريحاً من المطوّر.

──────────────────────────────────
باستخدامك لهذا التطبيق فإنك توافق على جميع البنود أعلاه.
"""


# ─────────────────────────── main dialog ───────────────────────────

class SettingsDialog(QDialog):
    def __init__(self, config: dict, parent=None):
        """Initialize SettingsDialog with a working copy of the configuration."""
        super().__init__(parent)
        self.config = config.copy()
        self.setWindowTitle(get_text("Settings — PhantomEar", self.config.get("app_language", "en")))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setMinimumWidth(560)
        self.setMinimumHeight(540)
        self.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        self.setStyleSheet(DIALOG_STYLE)
        self._build_ui()

    # ──── main layout ────

    def _build_ui(self) -> None:
        """Construct the main dialog layout with tabbed settings pages."""
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # Header
        header = QLabel(get_text("⚙  Settings", self.config.get("app_language", "en")))
        header.setStyleSheet(
            "font-size:17px;font-weight:bold;color:#e8eaf6;"
            "padding-bottom:6px;border-bottom:1px solid #2e2e3a;"
        )
        header.setAlignment(Qt.AlignCenter)
        root.addWidget(header)

        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.North)
        root.addWidget(self.tabs, 1)

        self.tabs.addTab(self._tab_keys(),        get_text("🔑 Keys", self.config.get("app_language", "en")))
        self.tabs.addTab(self._tab_model(),       get_text("🤖 Model", self.config.get("app_language", "en")))
        self.tabs.addTab(self._tab_appearance(),  get_text("🎨 Appearance", self.config.get("app_language", "en")))
        self.tabs.addTab(self._tab_stealth(),     get_text("👻 Stealth", self.config.get("app_language", "en")))
        self.tabs.addTab(self._tab_prompt(),      get_text("📝 Prompt", self.config.get("app_language", "en")))
        self.tabs.addTab(self._tab_donation(),    get_text("❤️ Donate", self.config.get("app_language", "en")))
        self.tabs.addTab(self._tab_terms(),       get_text("⚖️ Terms", self.config.get("app_language", "en")))

        # Footer buttons
        footer = QHBoxLayout()
        footer.setSpacing(10)
        save_btn = _btn(get_text("💾 Save & Apply", self.config.get("app_language", "en")), "#2a7a32", "#35963e")
        cancel_btn = _btn(get_text("Cancel", self.config.get("app_language", "en")), "#3a3a4a", "#4a4a5a", min_w=90)
        footer.addStretch()
        footer.addWidget(cancel_btn)
        footer.addWidget(save_btn)
        root.addLayout(footer)

        save_btn.clicked.connect(self._save_and_close)
        cancel_btn.clicked.connect(self.reject)

    # ──── Tab 1: API Keys ────

    def _tab_keys(self) -> QWidget:
        """Build the API Keys tab with OpenAI key input and test button."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        # OpenAI
        g = QGroupBox("OpenAI")
        g.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        gl = QFormLayout(g)
        gl.setSpacing(10)

        self.openai_key_edit = QLineEdit(self.config.get("openai_api_key", ""))
        self.openai_key_edit.setEchoMode(QLineEdit.Password)
        self.openai_key_edit.setPlaceholderText("sk-...")
        self.openai_key_edit.setMinimumWidth(320)

        show_cb = QCheckBox(get_text("Show", self.config.get("app_language", "en")))
        show_cb.stateChanged.connect(
            lambda s: self.openai_key_edit.setEchoMode(
                QLineEdit.Normal if s else QLineEdit.Password
            )
        )

        key_row = QHBoxLayout()
        key_row.addWidget(self.openai_key_edit, 1)
        key_row.addWidget(show_cb)

        gl.addRow("API Key:", key_row)

        self.test_btn = _btn(get_text("🔌 Test Connection", self.config.get("app_language", "en")), "#2a5a8a", "#3070aa", min_w=150)
        self.test_result = QLabel("")
        self.test_result.setStyleSheet("font-size:12px;")
        test_row = QHBoxLayout()
        test_row.addWidget(self.test_btn)
        test_row.addWidget(self.test_result)
        test_row.addStretch()
        gl.addRow("", test_row)
        layout.addWidget(g)

        # Ollama
        g2 = QGroupBox("Ollama (محلي)")
        g2.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        gl2 = QFormLayout(g2)
        gl2.setSpacing(10)
        self.ollama_url_edit = QLineEdit(self.config.get("ollama_url", "http://localhost:11434"))
        self.ollama_url_edit.setPlaceholderText("http://localhost:11434")
        gl2.addRow("URL:", self.ollama_url_edit)
        layout.addWidget(g2)

        # Gemini
        g3 = QGroupBox("Google Gemini")
        g3.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        gl3 = QFormLayout(g3)
        gl3.setSpacing(10)

        self.gemini_key_edit = QLineEdit(self.config.get("gemini_api_key", ""))
        self.gemini_key_edit.setEchoMode(QLineEdit.Password)
        self.gemini_key_edit.setPlaceholderText("AIza...")
        self.gemini_key_edit.setMinimumWidth(320)

        gemini_show_cb = QCheckBox(get_text("Show", self.config.get("app_language", "en")))
        gemini_show_cb.stateChanged.connect(
            lambda s: self.gemini_key_edit.setEchoMode(
                QLineEdit.Normal if s else QLineEdit.Password
            )
        )

        gemini_key_row = QHBoxLayout()
        gemini_key_row.addWidget(self.gemini_key_edit, 1)
        gemini_key_row.addWidget(gemini_show_cb)
        gl3.addRow("API Key:", gemini_key_row)
        layout.addWidget(g3)

        layout.addStretch()

        info = QLabel(get_text("ℹ️  API keys are saved locally.", self.config.get("app_language", "en")))
        info.setStyleSheet("color:#7a8a9a;font-size:12px;")
        info.setWordWrap(True)
        info.setAlignment(Qt.AlignCenter)
        layout.addWidget(info)

        self.test_btn.clicked.connect(self._test_openai_key)
        return w

    def _test_openai_key(self) -> None:
        """Test the OpenAI API key in a background thread to avoid blocking the UI."""
        self.test_btn.setEnabled(False)
        self.test_result.setText(get_text("⏳ Testing...", self.config.get("app_language", "en")))
        key = self.openai_key_edit.text().strip()

        def _run():
            try:
                import openai
                c = openai.OpenAI(api_key=key, timeout=10)
                c.models.list()
                return True, get_text("✅ Connection Successful", self.config.get("app_language", "en"))
            except Exception as e:
                msg = str(e)
                if "401" in msg or "Invalid" in msg:
                    return False, get_text("❌ Invalid Key", self.config.get("app_language", "en"))
                if "connect" in msg.lower() or "timeout" in msg.lower():
                    return False, get_text("❌ Connection Failed", self.config.get("app_language", "en"))
                return False, f"❌ {msg[:60]}"

        import threading
        def _worker():
            ok, msg = _run()
            self.test_result.setText(msg)
            self.test_result.setStyleSheet(
                f"color:{'#4CAF50' if ok else '#f44336'};font-size:12px;"
            )
            self.test_btn.setEnabled(True)

        threading.Thread(target=_worker, daemon=True).start()

    # ──── Tab 2: Model ────

    def _tab_model(self) -> QWidget:
        """Build the Model tab with AI provider, model name, and STT settings."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        g = QGroupBox(get_text("AI", self.config.get("app_language", "en")))
        g.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        fl = QFormLayout(g)
        fl.setSpacing(10)

        self.backend_combo = QComboBox()
        self.backend_combo.addItems(["openai", "gemini", "ollama"])
        self.backend_combo.setCurrentText(self.config.get("ai_backend", "openai"))
        fl.addRow(get_text("Provider:", self.config.get("app_language", "en")), self.backend_combo)

        self.openai_model_edit = QLineEdit(self.config.get("openai_model", "gpt-4o"))
        fl.addRow(get_text("OpenAI Model:", self.config.get("app_language", "en")), self.openai_model_edit)

        self.gemini_model_edit = QLineEdit(self.config.get("gemini_model", "gemini-2.0-flash"))
        self.gemini_model_edit.setPlaceholderText("gemini-2.0-flash / gemini-2.5-pro / gemini-1.5-pro")
        fl.addRow("Gemini Model:", self.gemini_model_edit)

        self.ollama_model_edit = QLineEdit(self.config.get("ollama_model", "llama3"))
        fl.addRow(get_text("Ollama Model:", self.config.get("app_language", "en")), self.ollama_model_edit)

        layout.addWidget(g)

        g2 = QGroupBox(get_text("Speech-to-Text (STT)", self.config.get("app_language", "en")))
        g2.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        fl2 = QFormLayout(g2)
        fl2.setSpacing(10)

        self.stt_combo = QComboBox()
        self.stt_combo.addItems(["openai_api", "local"])
        self.stt_combo.setCurrentText(self.config.get("stt_backend", "openai_api"))
        fl2.addRow(get_text("Provider:", self.config.get("app_language", "en")), self.stt_combo)

        self.whisper_model_edit = QLineEdit(self.config.get("whisper_model", "large-v3"))
        self.whisper_model_edit.setPlaceholderText("tiny / base / small / medium / large-v3")
        fl2.addRow(get_text("Whisper Model (Local):", self.config.get("app_language", "en")), self.whisper_model_edit)

        self.lang_combo = QComboBox()
        langs = [(get_text("auto — Auto", self.config.get("app_language", "en")), "auto"), (get_text("ar — Arabic", self.config.get("app_language", "en")), "ar"),
                 (get_text("en — English", self.config.get("app_language", "en")), "en"), (get_text("ar+en — Mixed", self.config.get("app_language", "en")), "auto")]
        for label, val in langs:
            self.lang_combo.addItem(label, val)
        cur_lang = self.config.get("language", "auto")
        idx = next((i for i in range(self.lang_combo.count())
                    if self.lang_combo.itemData(i) == cur_lang), 0)
        self.lang_combo.setCurrentIndex(idx)
        fl2.addRow(get_text("Input Language:", self.config.get("app_language", "en")), self.lang_combo)

        layout.addWidget(g2)
        layout.addStretch()
        return w

    # ──── Tab 3: Appearance ────

    def _tab_appearance(self) -> QWidget:
        """Build the Appearance tab with theme, font, opacity, and language options."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        g = QGroupBox("المظهر")
        g.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        fl = QFormLayout(g)
        fl.setSpacing(10)

        self.font_spin = QSpinBox()
        self.font_spin.setRange(10, 24)
        self.font_spin.setValue(int(self.config.get("font_size", 13)))
        fl.addRow(get_text("Font Size:", self.config.get("app_language", "en")), self.font_spin)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["dark", "light"])
        self.theme_combo.setCurrentText(self.config.get("theme", "dark"))
        fl.addRow(get_text("Theme:", self.config.get("app_language", "en")), self.theme_combo)

        # Application Language
        self.app_lang_combo = QComboBox()
        langs_ui = [(get_text("English", self.config.get("app_language", "en")), "en"), (get_text("Arabic", self.config.get("app_language", "en")), "ar")]
        for label, val in langs_ui:
            self.app_lang_combo.addItem(label, val)
        cur_app_lang = self.config.get("app_language", "en")
        idx_app_lang = next((i for i in range(self.app_lang_combo.count())
                    if self.app_lang_combo.itemData(i) == cur_app_lang), 0)
        self.app_lang_combo.setCurrentIndex(idx_app_lang)
        fl.addRow(get_text("Application Language:", self.config.get("app_language", "en")), self.app_lang_combo)

        # Opacity
        op_row = QHBoxLayout()
        self.opacity_spin = QSpinBox()
        self.opacity_spin.setRange(80, 100)
        self.opacity_spin.setSuffix(" %")
        self.opacity_spin.setValue(int(self.config.get("overlay_opacity", 1.0) * 100))
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(80, 100)
        self.opacity_slider.setValue(self.opacity_spin.value())
        self.opacity_slider.setMinimumWidth(160)
        self.opacity_spin.valueChanged.connect(self.opacity_slider.setValue)
        self.opacity_slider.valueChanged.connect(self.opacity_spin.setValue)
        op_row.addWidget(self.opacity_slider, 1)
        op_row.addWidget(self.opacity_spin)
        fl.addRow(get_text("Opacity (80-100%):", self.config.get("app_language", "en")), op_row)

        layout.addWidget(g)
        layout.addStretch()
        return w

    # ──── Tab 4: System Prompt ────

    def _tab_prompt(self) -> QWidget:
        """Build the Prompt tab with editable system prompt and restore-default button."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        info = QLabel(
            get_text("Customize the model prompt...", self.config.get("app_language", "en"))
        )
        info.setWordWrap(True)
        info.setStyleSheet("color:#9090aa;font-size:12px;")
        info.setAlignment(Qt.AlignRight if is_rtl(self.config.get("app_language", "en")) else Qt.AlignLeft)
        layout.addWidget(info)

        self.prompt_edit = QTextEdit()
        self.prompt_edit.setPlaceholderText("اكتب تعليمات النموذج هنا...")
        self.prompt_edit.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        self.prompt_edit.setPlainText(self.config.get("system_prompt", ""))
        self.prompt_edit.setMinimumHeight(200)
        self.prompt_edit.setFont(QFont("Noto Naskh Arabic", 12))
        layout.addWidget(self.prompt_edit, 1)

        reset_btn = _btn(get_text("↺ Restore Default", self.config.get("app_language", "en")), "#5a3a1a", "#7a4a20", min_w=200)
        reset_btn.clicked.connect(self._reset_prompt)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(reset_btn)
        layout.addLayout(row)
        return w

    def _reset_prompt(self) -> None:
        """Reset the system prompt text box to the factory default."""
        from config import DEFAULT_SYSTEM_PROMPT
        self.prompt_edit.setPlainText(DEFAULT_SYSTEM_PROMPT)

    # ──── Tab: Stealth ────

    def _tab_stealth(self) -> QWidget:
        """Build the Stealth tab with advanced undetectable mode options."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        lang = self.config.get("app_language", "en")

        g = QGroupBox(get_text("👻 Stealth", lang))
        g.setLayoutDirection(Qt.RightToLeft if is_rtl(lang) else Qt.LeftToRight)
        fl = QFormLayout(g)
        fl.setSpacing(12)

        # Process Disguise
        self.process_disguise_cb = QCheckBox(get_text("Hide from task managers and screen recorders", lang))
        self.process_disguise_cb.setChecked(self.config.get("process_disguise", True))
        fl.addRow(get_text("Process Disguise:", lang), self.process_disguise_cb)

        # Screen Share Evasion
        self.screen_share_cb = QCheckBox(get_text("Auto-hide when screen sharing is detected", lang))
        self.screen_share_cb.setChecked(self.config.get("screen_share_evasion", True))
        fl.addRow(get_text("Screen Share Evasion:", lang), self.screen_share_cb)

        # Anti-Screenshot
        self.anti_screenshot_cb = QCheckBox(get_text("Exclude overlay from screenshots", lang))
        self.anti_screenshot_cb.setChecked(self.config.get("anti_screenshot", True))
        fl.addRow(get_text("Anti-Screenshot:", lang), self.anti_screenshot_cb)

        layout.addWidget(g)

        # Shortcuts reference
        shortcuts_text = (
            "⌨️ Keyboard Shortcuts:\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "Ctrl+Shift+H / Q  →  Panic Hide (instant)\n"
            "Ctrl+Shift+M       →  Toggle Visibility\n"
            "Ctrl+Shift+G       →  Ghost Mode (50% opacity)\n"
            "Ctrl+Shift+T       →  Click-Through Mode\n"
            "Ctrl+Shift+S       →  Split Screen\n"
            "Ctrl+Shift+C       →  Clear All\n"
            "Escape             →  Hide"
        )
        info = QLabel(shortcuts_text)
        info.setStyleSheet(
            "color:#9090aa;font-size:12px;font-family:monospace;"
            "background:#1a1a22;padding:12px;border-radius:8px;"
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addStretch()
        return w

    # ──── Tab 5: Donation ────

    def _tab_donation(self) -> QWidget:
        """Build the Donation tab with PayPal, Ko-fi, and IBAN support links."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)

        header = QLabel(get_text("Thank you for your support ❤️", self.config.get("app_language", "en")))
        header.setAlignment(Qt.AlignCenter)
        header.setStyleSheet("font-size:18px;font-weight:bold;color:#f06292;padding:8px 0;")
        layout.addWidget(header)

        desc = QLabel(get_text("This tool is free and open source.", self.config.get("app_language", "en")) + "\n" + get_text("If you find it useful, you can support its development.", self.config.get("app_language", "en")))
        desc.setAlignment(Qt.AlignCenter)
        desc.setWordWrap(True)
        desc.setStyleSheet("color:#bbbbd0;font-size:13px;line-height:1.6;")
        layout.addWidget(desc)

        layout.addSpacing(8)

        # PayPal
        lang = self.config.get("app_language", "en")
        layout.addWidget(_section("PayPal", lang))
        paypal_row = QHBoxLayout()
        self.paypal_edit = QLineEdit(self.config.get("donation_paypal", ""))
        self.paypal_edit.setPlaceholderText("https://paypal.me/YOUR_PAYPAL")
        paypal_row.addWidget(self.paypal_edit, 1)
        open_pp = _btn(get_text("🔗 Open", self.config.get("app_language", "en")), "#1a3a6a", "#2a4a7a", min_w=70)
        open_pp.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl(self.paypal_edit.text().strip() or "https://www.paypal.com")
        ))
        copy_pp = _btn(get_text("📋 Copy", self.config.get("app_language", "en")), "#2a3a4a", "#3a4a5a", min_w=70)
        copy_pp.clicked.connect(lambda: self._copy_to_clipboard(self.paypal_edit.text()))
        paypal_row.addWidget(open_pp)
        paypal_row.addWidget(copy_pp)
        layout.addLayout(paypal_row)

        # Ko-fi
        layout.addWidget(_section("Ko-fi", lang))
        kofi_row = QHBoxLayout()
        self.kofi_edit = QLineEdit(self.config.get("donation_kofi", ""))
        self.kofi_edit.setPlaceholderText("https://ko-fi.com/YOUR_KOFI")
        kofi_row.addWidget(self.kofi_edit, 1)
        open_kf = _btn(get_text("🔗 Open", self.config.get("app_language", "en")), "#1a3a6a", "#2a4a7a", min_w=70)
        open_kf.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl(self.kofi_edit.text().strip() or "https://ko-fi.com")
        ))
        copy_kf = _btn(get_text("📋 Copy", self.config.get("app_language", "en")), "#2a3a4a", "#3a4a5a", min_w=70)
        copy_kf.clicked.connect(lambda: self._copy_to_clipboard(self.kofi_edit.text()))
        kofi_row.addWidget(open_kf)
        kofi_row.addWidget(copy_kf)
        layout.addLayout(kofi_row)

        # IBAN / Bank transfer
        layout.addWidget(_section(get_text("Bank / IBAN", lang), lang))
        iban_row = QHBoxLayout()
        self.iban_edit = QLineEdit(self.config.get("donation_iban", ""))
        self.iban_edit.setPlaceholderText("SA00 0000 0000 0000 0000 0000")
        self.iban_edit.setLayoutDirection(Qt.LeftToRight)
        iban_row.addWidget(self.iban_edit, 1)
        copy_iban = _btn(get_text("📋 Copy", self.config.get("app_language", "en")), "#2a3a4a", "#3a4a5a", min_w=90)
        copy_iban.clicked.connect(lambda: self._copy_to_clipboard(self.iban_edit.text()))
        iban_row.addWidget(copy_iban)
        layout.addLayout(iban_row)

        layout.addStretch()

        note = QLabel("ℹ️  روابط الدعم تُحفظ محلياً ولا تُرسَل لأي جهة.")
        note.setAlignment(Qt.AlignCenter)
        note.setStyleSheet("color:#5a6a7a;font-size:11px;")
        layout.addWidget(note)
        return w

    def _copy_to_clipboard(self, text: str) -> None:
        """Copy the given text to the system clipboard."""
        from PyQt5.QtWidgets import QApplication
        QApplication.clipboard().setText(text.strip())

    # ──── Tab 6: Terms ────

    def _tab_terms(self) -> QWidget:
        """Build the Terms tab with usage disclaimer and acceptance checkbox."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        inner = QLabel(TERMS_TEXT)
        inner.setWordWrap(True)
        inner.setTextFormat(Qt.PlainText)
        inner.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        inner.setAlignment((Qt.AlignRight if is_rtl(self.config.get("app_language", "en")) else Qt.AlignLeft) | Qt.AlignTop)
        inner.setStyleSheet(
            "color:#c0c0d8;font-size:13px;line-height:1.7;"
            "padding:12px;background:#1a1a22;"
        )
        inner.setMargin(8)
        scroll.setWidget(inner)
        layout.addWidget(scroll, 1)

        self.agree_check = QCheckBox(get_text("I have read and accept these terms", self.config.get("app_language", "en")))
        self.agree_check.setChecked(not self.config.get("first_run", True))
        self.agree_check.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        layout.addWidget(self.agree_check)
        return w

    # ──── Save ────

    def _save_and_close(self) -> None:
        """Collect all widget values into config, persist to disk, and close the dialog."""
        self.config["openai_api_key"] = self.openai_key_edit.text().strip()
        self.config["gemini_api_key"] = self.gemini_key_edit.text().strip()
        self.config["ollama_url"] = self.ollama_url_edit.text().strip()
        self.config["ai_backend"] = self.backend_combo.currentText()
        self.config["openai_model"] = self.openai_model_edit.text().strip()
        self.config["gemini_model"] = self.gemini_model_edit.text().strip()
        self.config["ollama_model"] = self.ollama_model_edit.text().strip()
        self.config["stt_backend"] = self.stt_combo.currentText()
        self.config["whisper_model"] = self.whisper_model_edit.text().strip()
        self.config["language"] = self.lang_combo.currentData()
        self.config["font_size"] = self.font_spin.value()
        self.config["theme"] = self.theme_combo.currentText()
        self.config["app_language"] = self.app_lang_combo.currentData()
        self.config["overlay_opacity"] = round(self.opacity_spin.value() / 100.0, 2)
        self.config["system_prompt"] = self.prompt_edit.toPlainText().strip()
        self.config["donation_paypal"] = self.paypal_edit.text().strip()
        self.config["donation_kofi"] = self.kofi_edit.text().strip()
        self.config["donation_iban"] = self.iban_edit.text().strip()
        self.config["first_run"] = not self.agree_check.isChecked()
        # Stealth settings
        self.config["process_disguise"] = self.process_disguise_cb.isChecked()
        self.config["screen_share_evasion"] = self.screen_share_cb.isChecked()
        self.config["anti_screenshot"] = self.anti_screenshot_cb.isChecked()

        save_config(self.config)
        self.accept()

    def get_config(self) -> dict:
        """Return the current (possibly modified) configuration dictionary."""
        return self.config


# ─────────────────────────── first-run dialog ───────────────────────────

class FirstRunDialog(QDialog):
    """Shown once on first launch — requires user to accept terms."""

    def __init__(self, config: dict = None, parent=None):
        super().__init__(parent)
        self.config = config or {"app_language": "en"}
        self.setWindowTitle(get_text("Welcome — PhantomEar", self.config.get("app_language", "en")))
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setMinimumWidth(500)
        self.setMinimumHeight(420)
        self.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        self.setStyleSheet(DIALOG_STYLE)
        self._build()

    def _build(self) -> None:
        """Construct the first-run welcome dialog with terms and start button."""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(14)

        title = QLabel("👻  PhantomEar")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:22px;font-weight:bold;color:#e8eaf6;")
        lay.addWidget(title)

        sub = QLabel(get_text("Smart Interview Assistant", self.config.get("app_language", "en")))
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("font-size:14px;color:#8888aa;margin-bottom:10px;")
        lay.addWidget(sub)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QLabel(TERMS_TEXT)
        inner.setWordWrap(True)
        inner.setTextFormat(Qt.PlainText)
        inner.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        inner.setAlignment((Qt.AlignRight if is_rtl(self.config.get("app_language", "en")) else Qt.AlignLeft) | Qt.AlignTop)
        inner.setStyleSheet("color:#c0c0d8;font-size:12px;padding:10px;background:#1a1a22;")
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        self.agree_cb = QCheckBox(get_text("I have read and accept these terms", self.config.get("app_language", "en")))
        self.agree_cb.setLayoutDirection(Qt.RightToLeft if is_rtl(self.config.get("app_language", "en")) else Qt.LeftToRight)
        lay.addWidget(self.agree_cb)

        row = QHBoxLayout()
        self.start_btn = _btn(get_text("Start ✓", self.config.get("app_language", "en")), "#2a7a32", "#35963e")
        self.start_btn.setEnabled(False)
        cancel_btn = _btn(get_text("Exit", self.config.get("app_language", "en")), "#6a1a1a", "#8a2a2a", min_w=90)
        row.addStretch()
        row.addWidget(cancel_btn)
        row.addWidget(self.start_btn)
        lay.addLayout(row)

        self.agree_cb.stateChanged.connect(
            lambda s: self.start_btn.setEnabled(bool(s))
        )
        self.start_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)
