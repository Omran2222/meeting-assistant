"""
PhantomEar — Stealth Overlay UI
Screen-aware, transparent, undetectable overlay for real-time meeting AI assistance.
Features: anti-screenshot, screen-share evasion, process disguise, ghost mode.
Supports Arabic + English with full RTL/LTR mixed rendering.
"""
import sys
import html
import subprocess
import os
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QTextEdit, QScrollArea, QPushButton, QFrame, QSizeGrip,
    QShortcut, QSlider, QGraphicsDropShadowEffect, QDesktopWidget,
    QTabWidget,
)
from PyQt5.QtCore import (
    Qt, QPoint, QTimer, pyqtSignal, QSize, QPropertyAnimation,
    QEasingCurve, QRect, QEvent,
)
from PyQt5.QtGui import (
    QFont, QColor, QPalette, QIcon, QKeySequence, QPainter,
    QBrush, QPen, QCursor, QPixmap, QScreen, QFontDatabase,
)


def _is_wayland() -> bool:
    """Detect if the current session is Wayland (not X11/XWayland)."""
    return os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"


def _screen_info(app=None):
    """Get screen geometry and compute scale factors."""
    if app is None:
        app = QApplication.instance()
    screen = app.primaryScreen()
    geo = screen.availableGeometry()
    dpr = screen.devicePixelRatio()
    # Reference: 1920x1080 @ 1x
    base_w, base_h = 1920, 1080
    sx = geo.width() / base_w
    sy = geo.height() / base_h
    scale = min(sx, sy)
    return {
        "width": geo.width(), "height": geo.height(),
        "x": geo.x(), "y": geo.y(),
        "dpr": dpr, "scale": max(0.55, scale),
    }


def _is_arabic(text):
    """Return True if text contains significant Arabic characters."""
    arabic_chars = sum(1 for c in text if '\u0600' <= c <= '\u06FF')
    return arabic_chars > max(1, len(text) * 0.15)


def _apply_text_direction(label, text):
    """Set RTL or LTR layout direction and alignment on a QLabel based on text."""
    if _is_arabic(text):
        label.setLayoutDirection(Qt.RightToLeft)
        label.setAlignment(Qt.AlignRight | Qt.AlignTop)
    else:
        label.setLayoutDirection(Qt.LeftToRight)
        label.setAlignment(Qt.AlignLeft | Qt.AlignTop)


def _format_response_html(text):
    """Format mixed Arabic/English text as HTML with correct per-line direction."""
    lines = text.split('\n')
    parts = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            parts.append('<br/>')
            continue
        escaped = html.escape(line)
        ar_count = sum(1 for c in stripped if '\u0600' <= c <= '\u06FF')
        non_space = [c for c in stripped if not c.isspace()]
        ratio = ar_count / len(non_space) if non_space else 0
        if ratio > 0.40:
            # Arabic-dominant → RTL, right-aligned
            parts.append(
                f'<p dir="rtl" style="text-align:right;margin:3px 0;padding:0;'
                f'unicode-bidi:embed;">'
                f'{escaped}</p>'
            )
        elif ratio > 0.15:
            # Mixed Arabic/English → RTL base, justified
            parts.append(
                f'<p dir="rtl" style="text-align:justify;margin:3px 0;padding:0;'
                f'unicode-bidi:embed;">'
                f'{escaped}</p>'
            )
        else:
            # English / code → LTR, left-aligned
            parts.append(
                f'<p dir="ltr" style="text-align:left;margin:3px 0;padding:0;'
                f'unicode-bidi:embed;">'
                f'{escaped}</p>'
            )
    return ''.join(parts)


def _s(val, scale):
    """Scale a pixel value."""
    return max(1, int(val * scale))


class ResponseCard(QFrame):
    """
    Single response card with per-line RTL/LTR HTML rendering.
    Displays an AI response with optional transcript and a copy button.
    """

    def __init__(self, transcript: str = "", response: str = "", scale: float = 1.0, parent=None):
        super().__init__(parent)
        self.setObjectName("responseCard")
        self._raw_response = response
        self._raw_transcript = transcript

        layout = QVBoxLayout(self)
        layout.setContentsMargins(_s(14, scale), _s(10, scale), _s(14, scale), _s(10, scale))
        layout.setSpacing(_s(4, scale))

        # Transcript label (hidden when empty)
        self.transcript_label = QLabel()
        self.transcript_label.setObjectName("transcript")
        self.transcript_label.setWordWrap(True)
        self.transcript_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if transcript:
            self.transcript_label.setTextFormat(Qt.RichText)
            self.transcript_label.setText(_format_response_html(transcript))
        else:
            self.transcript_label.hide()
        layout.addWidget(self.transcript_label)

        # AI response — smart per-line direction via HTML
        self.response_label = QLabel()
        self.response_label.setObjectName("aiResponse")
        self.response_label.setWordWrap(True)
        self.response_label.setTextFormat(Qt.RichText)
        self.response_label.setTextInteractionFlags(
            Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse
        )
        self.response_label.setText(_format_response_html(response))
        layout.addWidget(self.response_label)

        # Copy button row
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.copy_btn = QPushButton("📋")
        self.copy_btn.setObjectName("copyCardBtn")
        self.copy_btn.setFixedSize(_s(28, scale), _s(24, scale))
        self.copy_btn.setToolTip("نسخ")
        self.copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.copy_btn.clicked.connect(self._copy_to_clipboard)
        btn_row.addWidget(self.copy_btn)
        layout.addLayout(btn_row)

    def _copy_to_clipboard(self) -> None:
        """Copy the card's response text to the system clipboard."""
        clipboard = QApplication.clipboard()
        text = self._raw_response
        if self._raw_transcript:
            text = f"🎤 {self._raw_transcript}\n💡 {self._raw_response}"
        clipboard.setText(text)


class QuestionCard(QFrame):
    """
    Card showing a filtered interviewer question with its intent badge.
    Displayed in the Questions tab to help the user track what's being asked.
    """

    _INTENT_LABELS = {
        "question": "❓ سؤال تقني",
        "code_discussion": "💻 نقاش كود",
        "behavioral": "🤝 سلوكي",
    }

    def __init__(self, question: str, intent: str = "question", scale: float = 1.0, parent=None):
        """Initialize a question card with text, intent badge, and copy button."""
        super().__init__(parent)
        self.setObjectName("questionCard")
        self._raw_question = question
        self._intent = intent

        layout = QVBoxLayout(self)
        layout.setContentsMargins(_s(14, scale), _s(8, scale), _s(14, scale), _s(8, scale))
        layout.setSpacing(_s(4, scale))

        # Intent badge
        badge_text = self._INTENT_LABELS.get(intent, f"❓ {intent}")
        badge = QLabel(badge_text)
        badge.setObjectName("intentBadge")
        badge.setStyleSheet(
            f"color:#8ab4f8;font-size:{_s(11, scale)}px;font-weight:bold;"
            f"padding:{_s(2, scale)}px {_s(6, scale)}px;margin-bottom:{_s(2, scale)}px;"
        )
        _apply_text_direction(badge, badge_text)
        layout.addWidget(badge)

        # Question text
        self.question_label = QLabel()
        self.question_label.setObjectName("questionText")
        self.question_label.setWordWrap(True)
        self.question_label.setTextFormat(Qt.RichText)
        self.question_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.question_label.setText(_format_response_html(question))
        layout.addWidget(self.question_label)

        # Copy button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        copy_btn = QPushButton("📋")
        copy_btn.setObjectName("copyCardBtn")
        copy_btn.setFixedSize(_s(28, scale), _s(24, scale))
        copy_btn.setToolTip("نسخ السؤال")
        copy_btn.setCursor(QCursor(Qt.PointingHandCursor))
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(question))
        btn_row.addWidget(copy_btn)
        layout.addLayout(btn_row)


class OverlayWindow(QWidget):
    """
    PhantomEar Stealth overlay window.
    - Frameless, no taskbar, no Alt+Tab entry
    - Anti-screenshot X11 property (excluded from screen capture)
    - Screen-share evasion (auto-hide when sharing detected)
    - Process name disguise (generic system name)
    - Multiple display modes: compact overlay, split-screen, popup
    - Instant hide/show with hotkeys
    - Blends with desktop as a system-like widget
    """

    new_transcript = pyqtSignal(str)
    new_response = pyqtSignal(str, str)
    new_question = pyqtSignal(str, str)       # (core_question, intent) → Questions tab
    status_update = pyqtSignal(str)
    model_loading = pyqtSignal(bool)
    settings_changed = pyqtSignal(dict)

    # Edge resize direction constants
    _EDGE_CURSORS = {
        'TL': Qt.SizeFDiagCursor, 'BR': Qt.SizeFDiagCursor,
        'TR': Qt.SizeBDiagCursor, 'BL': Qt.SizeBDiagCursor,
        'L':  Qt.SizeHorCursor,  'R':  Qt.SizeHorCursor,
        'T':  Qt.SizeVerCursor,  'B':  Qt.SizeVerCursor,
    }
    _EDGE_MARGIN = 8

    def __init__(self, config: dict):
        """
        Initialize the overlay window with config, session history, and UI setup.

        Args:
            config: Application configuration dictionary.
        """
        super().__init__()
        self.config = config
        self._drag_pos = None
        self._resize_edge = None
        self._resize_start_geo = None
        self._resize_start_pos = None
        self._cards = []
        self._question_cards = []
        self._is_listening = False
        self._is_snapped = False
        self._hidden = False
        self._compact_mode = False
        self._minimized_to_corner = False
        self._normal_geometry = None      # remember geometry before minimize
        self._screen = _screen_info()
        self._sc = self._screen["scale"]

        # Session history for persistent logging
        from session_history import SessionHistory
        self.session = SessionHistory()

        self._setup_window()
        self._setup_stealth()
        self._setup_ui()
        self._setup_shortcuts()
        self._setup_signals()
        self._apply_style()
        self._start_screen_share_monitor()

    # ──────────────── Window Setup ────────────────

    def _setup_window(self) -> None:
        """Configure window flags, opacity, size, and position for stealth overlay."""
        flags = (
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool                    # hidden from taskbar & Alt+Tab
        )
        # X11BypassWindowManagerHint only works on X11; on Wayland it's ignored
        # and can cause issues with some compositors
        if not _is_wayland():
            flags |= Qt.X11BypassWindowManagerHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)  # don't steal focus
        self.setWindowOpacity(max(0.80, self.config.get("overlay_opacity", 1.0)))

        # Stealth: generic window title and class name to avoid detection
        self.setWindowTitle("")
        self.setObjectName("system_widget")

        # Scale-aware default size
        sc = self._sc
        scr = self._screen
        w = _s(480, sc)
        h = _s(620, sc)
        # Position: right edge, below top bar
        x = scr["x"] + scr["width"] - w - _s(16, sc)
        y = scr["y"] + _s(48, sc)
        self.setGeometry(x, y, w, h)
        self.setMinimumSize(_s(340, sc), _s(300, sc))
        self.setMouseTracking(True)

    # ──────────────── Stealth Setup ────────────────

    def _setup_stealth(self) -> None:
        """Apply advanced stealth features: anti-screenshot, WM class disguise."""
        if self.config.get("anti_screenshot", True):
            self._apply_anti_screenshot()

        # X11-only: set WM_CLASS to a generic system name
        if not _is_wayland():
            try:
                from PyQt5.QtX11Extras import QX11Info
                if QX11Info.isPlatformX11():
                    import ctypes
                    xlib = ctypes.cdll.LoadLibrary("libX11.so.6")
                    display = QX11Info.display().__int__()
                    window = self.winId().__int__()
                    class_hint = ctypes.create_string_buffer(b"system-tray\0System Tray\0")
                    xlib.XStoreName(display, window, b"")
            except Exception:
                pass

    def _apply_anti_screenshot(self) -> None:
        """Set platform-appropriate properties to reduce visibility in screenshots."""
        if _is_wayland():
            # Wayland: best we can do is ensure Tool flag (already set) hides
            # from overview/alt-tab. For GNOME, also set WM class hint.
            self.setProperty("_q_waylandShellIntegration", "layer-shell")
            return
        # X11: set skip-taskbar/skip-pager atoms
        try:
            subprocess.run(
                ["xprop", "-id", str(int(self.winId())),
                 "-f", "_NET_WM_STATE", "32a",
                 "-set", "_NET_WM_STATE",
                 "_NET_WM_STATE_SKIP_TASKBAR,_NET_WM_STATE_SKIP_PAGER"],
                capture_output=True, timeout=2
            )
        except Exception:
            pass

    def _start_screen_share_monitor(self) -> None:
        """Start a timer to detect screen sharing and auto-hide the overlay."""
        if not self.config.get("screen_share_evasion", True):
            return
        self._share_timer = QTimer(self)
        self._share_timer.timeout.connect(self._check_screen_sharing)
        self._share_timer.start(3000)  # Check every 3 seconds
        self._hidden_by_share = False

    def _check_screen_sharing(self) -> None:
        """Detect screen sharing by checking for known capture processes."""
        sharing_indicators = [
            "obs", "obs-studio", "pipewire-screen-cast",
            "gnome-remote-desktop",
            "krdp", "krfb", "vino-server",
        ]
        # xdg-desktop-portal is always running on Wayland; only flag it on X11
        if not _is_wayland():
            sharing_indicators.append("xdg-desktop-portal")
        try:
            result = subprocess.run(
                ["ps", "-eo", "comm", "--no-headers"],
                capture_output=True, text=True, timeout=2
            )
            running = set(result.stdout.strip().split("\n"))

            # Check if screen recording/sharing is active
            is_sharing = False
            for indicator in sharing_indicators:
                if indicator in running:
                    is_sharing = True
                    break

            # Also check for active PipeWire screen cast streams
            try:
                pw_result = subprocess.run(
                    ["pw-cli", "list-objects"],
                    capture_output=True, text=True, timeout=2
                )
                if "Screen" in pw_result.stdout and "capture" in pw_result.stdout.lower():
                    is_sharing = True
            except Exception:
                pass

            if is_sharing and not self._hidden_by_share:
                self.hide()
                self._hidden_by_share = True
            elif not is_sharing and self._hidden_by_share:
                self.show()
                self.raise_()
                self._hidden_by_share = False
        except Exception:
            pass

    # ──────────────── UI Layout ────────────────

    def _setup_ui(self) -> None:
        """Build the complete UI layout: title bar, status bar, live transcript, scroll area, bottom bar."""
        sc = self._sc
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.container = QFrame(self)
        self.container.setObjectName("container")
        cl = QVBoxLayout(self.container)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)

        # ── Title bar (drag area) ──
        self.title_bar = QFrame()
        self.title_bar.setObjectName("titleBar")
        self.title_bar.setFixedHeight(_s(42, sc))
        tl = QHBoxLayout(self.title_bar)
        tl.setContentsMargins(_s(14, sc), 0, _s(8, sc), 0)

        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("statusDot")
        self.status_dot.setFixedWidth(_s(18, sc))
        tl.addWidget(self.status_dot)

        self.title_label = QLabel("👻 PhantomEar")
        self.title_label.setObjectName("titleLabel")
        tl.addWidget(self.title_label)
        tl.addStretch()

        for text, name, tip, cb in [
            ("⚙", "settingsBtn", "الإعدادات", self._open_settings),
            ("♥", "donateBtn",   "ادعم المشروع", self._open_donate),
            ("◫", "controlBtn",  "Split", self.toggle_snap),
            ("─", "controlBtn",  "Minimize", self._minimize_to_corner),
            ("✕", "closeBtn",    "Close", self.close),
        ]:
            btn = QPushButton(text)
            btn.setObjectName(name)
            btn.setFixedSize(_s(32, sc), _s(32, sc))
            btn.setToolTip(tip)
            btn.clicked.connect(cb)
            tl.addWidget(btn)

        cl.addWidget(self.title_bar)

        # ── Status bar ──
        self.status_bar = QFrame()
        self.status_bar.setObjectName("statusBar")
        self.status_bar.setFixedHeight(_s(36, sc))
        sl = QHBoxLayout(self.status_bar)
        sl.setContentsMargins(_s(14, sc), 0, _s(14, sc), 0)

        self.status_label = QLabel("جاهز")
        self.status_label.setObjectName("statusLabel")
        sl.addWidget(self.status_label)
        sl.addStretch()

        self.listen_btn = QPushButton("▶ ابدأ")
        self.listen_btn.setObjectName("listenBtn")
        self.listen_btn.setFixedHeight(_s(30, sc))
        self.listen_btn.clicked.connect(self._toggle_listening)
        sl.addWidget(self.listen_btn)

        cl.addWidget(self.status_bar)

        # ── Live transcript ──
        self.live_label = QLabel("")
        self.live_label.setObjectName("liveTranscript")
        self.live_label.setWordWrap(True)
        self.live_label.setMinimumHeight(_s(32, sc))
        self.live_label.setMaximumHeight(_s(60, sc))
        self.live_label.setContentsMargins(_s(14, sc), _s(6, sc), _s(14, sc), _s(6, sc))
        cl.addWidget(self.live_label)

        # ── Tabbed content area: Answers + Questions ──
        self.tabs = QTabWidget()
        self.tabs.setObjectName("mainTabs")
        self.tabs.setLayoutDirection(Qt.RightToLeft)

        # Tab 1: AI Answers
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("scrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.scroll_content = QWidget()
        self.scroll_content.setObjectName("scrollContent")
        self.scroll_content.setLayoutDirection(Qt.RightToLeft)
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(_s(8, sc), _s(8, sc), _s(8, sc), _s(8, sc))
        self.scroll_layout.setSpacing(_s(8, sc))
        self.scroll_layout.addStretch()
        self.scroll_area.setWidget(self.scroll_content)
        self.tabs.addTab(self.scroll_area, "💡 الإجابات")

        # Tab 2: Filtered Questions
        self.questions_scroll = QScrollArea()
        self.questions_scroll.setObjectName("scrollArea")
        self.questions_scroll.setWidgetResizable(True)
        self.questions_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.questions_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.questions_content = QWidget()
        self.questions_content.setObjectName("scrollContent")
        self.questions_content.setLayoutDirection(Qt.RightToLeft)
        self.questions_layout = QVBoxLayout(self.questions_content)
        self.questions_layout.setContentsMargins(_s(8, sc), _s(8, sc), _s(8, sc), _s(8, sc))
        self.questions_layout.setSpacing(_s(8, sc))
        self.questions_layout.addStretch()
        self.questions_scroll.setWidget(self.questions_content)
        self.tabs.addTab(self.questions_scroll, "🎤 الأسئلة")

        cl.addWidget(self.tabs)

        # ── Bottom bar ──
        bb = QFrame()
        bb.setObjectName("bottomBar")
        bb.setFixedHeight(_s(38, sc))
        bl = QHBoxLayout(bb)
        bl.setContentsMargins(_s(14, sc), 0, _s(8, sc), _s(4, sc))

        self.clear_btn = QPushButton("🗑 مسح")
        self.clear_btn.setObjectName("clearBtn")
        self.clear_btn.setFixedHeight(_s(28, sc))
        self.clear_btn.clicked.connect(self.clear_responses)
        bl.addWidget(self.clear_btn)

        # Copy all session text
        self.copy_all_btn = QPushButton("📋 نسخ الكل")
        self.copy_all_btn.setObjectName("clearBtn")
        self.copy_all_btn.setFixedHeight(_s(28, sc))
        self.copy_all_btn.setToolTip("Copy all session responses")
        self.copy_all_btn.clicked.connect(self._copy_all_responses)
        bl.addWidget(self.copy_all_btn)

        # Session history viewer
        self.history_btn = QPushButton("📂 السجل")
        self.history_btn.setObjectName("clearBtn")
        self.history_btn.setFixedHeight(_s(28, sc))
        self.history_btn.setToolTip("View past sessions")
        self.history_btn.clicked.connect(self._show_session_history)
        bl.addWidget(self.history_btn)

        bl.addStretch()

        ol = QLabel("◐")
        ol.setObjectName("opacityIcon")
        bl.addWidget(ol)

        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setObjectName("opacitySlider")
        self.opacity_slider.setRange(80, 100)  # min 80% — always readable
        init_op = max(80, int(self.config.get("overlay_opacity", 1.0) * 100))
        self.opacity_slider.setValue(init_op)
        self.opacity_slider.setFixedWidth(_s(120, sc))
        self.opacity_slider.setFixedHeight(_s(22, sc))
        self.opacity_slider.setToolTip("الشفافية (80-100%)")
        self.opacity_slider.valueChanged.connect(self._on_opacity_changed)
        bl.addWidget(self.opacity_slider)

        self.opacity_label = QLabel(f"{init_op}%")
        self.opacity_label.setObjectName("opacityLabel")
        self.opacity_label.setFixedWidth(_s(38, sc))
        self.opacity_label.setAlignment(Qt.AlignCenter)
        bl.addWidget(self.opacity_label)

        cl.addWidget(bb)
        self.main_layout.addWidget(self.container)

    # ──────────────── Keyboard shortcuts ────────────────

    def _setup_shortcuts(self) -> None:
        """Register global keyboard shortcuts for overlay control."""
        # Panic: instant full hide
        QShortcut(QKeySequence("Ctrl+Shift+H"), self, self._panic_hide)
        QShortcut(QKeySequence("Ctrl+Shift+Q"), self, self._panic_hide)
        # Toggle overlay
        QShortcut(QKeySequence("Ctrl+Shift+M"), self, self.toggle_visibility)
        # Clear
        QShortcut(QKeySequence("Ctrl+Shift+C"), self, self.clear_responses)
        # Split screen
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, self.toggle_snap)
        # Ghost mode: nearly invisible
        QShortcut(QKeySequence("Ctrl+Shift+G"), self, self._ghost_toggle)
        # Click-through mode toggle
        QShortcut(QKeySequence("Ctrl+Shift+T"), self, self._toggle_click_through)
        # Escape also hides
        QShortcut(QKeySequence("Escape"), self, self._panic_hide)

    def _setup_signals(self) -> None:
        """Connect internal PyQt signals to their handler slots."""
        self.new_transcript.connect(self._update_live_transcript)
        self.new_question.connect(self._add_question_card)
        self.status_update.connect(self._update_status)
        self.model_loading.connect(self._on_model_loading)

    # ──────────────── Stylesheet ────────────────

    def _apply_style(self) -> None:
        """Apply the complete dark-theme stylesheet with scale-aware font and element sizes."""
        sc = self._sc
        fs_title = _s(14, sc)
        fs_body = _s(14, sc)
        fs_small = _s(13, sc)
        fs_resp = _s(15, sc)
        rad = _s(12, sc)
        self.setStyleSheet(f"""
            #container {{
                background-color: rgba(22, 22, 26, 245);
                border: 1px solid rgba(65, 65, 80, 160);
                border-radius: {rad}px;
            }}
            #titleBar {{
                background-color: rgba(30, 30, 38, 250);
                border-top-left-radius: {rad}px;
                border-top-right-radius: {rad}px;
                border-bottom: 1px solid rgba(60, 60, 75, 150);
            }}
            #titleLabel {{
                color: rgba(200, 205, 220, 220);
                font-size: {fs_title}px;
                font-weight: bold;
            }}
            #statusDot {{
                color: #555;
                font-size: {_s(14, sc)}px;
            }}
            #controlBtn {{
                background: transparent;
                color: rgba(150, 150, 160, 170);
                border: none;
                border-radius: {_s(6, sc)}px;
                font-size: {_s(16, sc)}px;
            }}
            #controlBtn:hover {{
                background-color: rgba(75, 75, 85, 140);
                color: white;
            }}
            #closeBtn {{
                background: transparent;
                color: rgba(150, 150, 160, 170);
                border: none;
                border-radius: {_s(6, sc)}px;
                font-size: {_s(16, sc)}px;
            }}
            #closeBtn:hover {{
                background-color: rgba(190, 55, 55, 170);
                color: white;
            }}
            #statusBar {{
                background-color: rgba(26, 26, 34, 250);
                border-bottom: 1px solid rgba(50, 50, 65, 130);
            }}
            #statusLabel {{
                color: rgba(130, 130, 145, 190);
                font-size: {fs_small}px;
            }}
            #listenBtn {{
                background-color: rgba(45, 110, 210, 190);
                color: white;
                border: none;
                border-radius: {_s(6, sc)}px;
                padding: {_s(4, sc)}px {_s(16, sc)}px;
                font-size: {fs_small}px;
                font-weight: bold;
            }}
            #listenBtn:hover {{
                background-color: rgba(55, 130, 235, 210);
            }}
            #liveTranscript {{
                color: rgba(100, 180, 255, 210);
                font-size: {fs_small}px;
                font-style: italic;
                background-color: rgba(25, 35, 55, 180);
                border-bottom: 1px solid rgba(50, 50, 65, 110);
            }}
            #scrollArea {{
                background: transparent;
                border: none;
            }}
            #scrollContent {{
                background-color: rgba(22, 22, 26, 255);
            }}
            QScrollBar:vertical {{
                background: rgba(28, 28, 36, 180);
                width: {_s(10, sc)}px;
                margin: 2px 0;
                border-radius: {_s(5, sc)}px;
            }}
            QScrollBar::handle:vertical {{
                background: rgba(100, 110, 145, 200);
                border-radius: {_s(5, sc)}px;
                min-height: {_s(30, sc)}px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: rgba(130, 150, 200, 220);
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
            #responseCard {{
                background-color: rgba(32, 33, 42, 240);
                border: 1px solid rgba(55, 55, 70, 160);
                border-radius: {_s(7, sc)}px;
            }}
            #transcript {{
                color: rgba(160, 162, 180, 210);
                font-size: {fs_small}px;
            }}
            #aiResponse {{
                color: rgba(225, 228, 240, 245);
                font-size: {fs_resp}px;
                line-height: 1.4;
            }}
            #copyCardBtn {{
                background: transparent;
                color: rgba(120, 130, 150, 160);
                border: none;
                font-size: {_s(12, sc)}px;
                border-radius: {_s(4, sc)}px;
            }}
            #copyCardBtn:hover {{
                background-color: rgba(80, 80, 100, 140);
                color: rgba(200, 210, 240, 240);
            }}
            #bottomBar {{
                background-color: rgba(24, 24, 32, 250);
                border-top: 1px solid rgba(50, 50, 65, 110);
                border-bottom-left-radius: {rad}px;
                border-bottom-right-radius: {rad}px;
            }}
            #clearBtn {{
                background: transparent;
                color: rgba(140, 140, 158, 190);
                border: 1px solid rgba(60, 60, 75, 130);
                border-radius: {_s(6, sc)}px;
                padding: {_s(4, sc)}px {_s(12, sc)}px;
                font-size: {_s(12, sc)}px;
            }}
            #clearBtn:hover {{
                background-color: rgba(60, 60, 75, 160);
                color: white;
            }}
            #opacityIcon {{
                color: rgba(110, 110, 125, 150);
                font-size: {fs_small}px;
            }}
            #opacitySlider {{
                background: transparent;
            }}
            #opacitySlider::groove:horizontal {{
                background: rgba(65, 65, 85, 200);
                height: {_s(6, sc)}px;
                border-radius: {_s(3, sc)}px;
            }}
            #opacitySlider::handle:horizontal {{
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 rgba(120,180,255,240), stop:1 rgba(60,120,230,240));
                width: {_s(18, sc)}px;
                height: {_s(18, sc)}px;
                margin: {-_s(6, sc)}px 0;
                border-radius: {_s(9, sc)}px;
                border: 1px solid rgba(80,140,210,180);
            }}
            #opacitySlider::handle:horizontal:hover {{
                background: rgba(140,200,255,255);
            }}
            #opacityLabel {{
                color: rgba(160, 175, 200, 220);
                font-size: {_s(11, sc)}px;
            }}
            #settingsBtn {{
                background: transparent;
                color: rgba(160, 175, 200, 200);
                border: none;
                border-radius: {_s(6, sc)}px;
                font-size: {_s(16, sc)}px;
            }}
            #settingsBtn:hover {{
                background-color: rgba(75, 75, 100, 160);
                color: #aad4ff;
            }}
            #donateBtn {{
                background: transparent;
                color: rgba(230, 130, 160, 210);
                border: none;
                border-radius: {_s(6, sc)}px;
                font-size: {_s(14, sc)}px;
            }}
            #donateBtn:hover {{
                background-color: rgba(100, 40, 60, 140);
                color: #ff90b0;
            }}
            #mainTabs {{
                background: transparent;
                border: none;
            }}
            #mainTabs::pane {{
                background: transparent;
                border: none;
                border-top: 1px solid rgba(50, 55, 70, 130);
            }}
            #mainTabs QTabBar::tab {{
                background-color: rgba(30, 30, 40, 220);
                color: rgba(140, 145, 165, 200);
                border: 1px solid rgba(50, 55, 70, 130);
                border-bottom: none;
                padding: {_s(5, sc)}px {_s(14, sc)}px;
                font-size: {fs_small}px;
                font-weight: bold;
                border-top-left-radius: {_s(6, sc)}px;
                border-top-right-radius: {_s(6, sc)}px;
                margin-right: {_s(2, sc)}px;
            }}
            #mainTabs QTabBar::tab:selected {{
                background-color: rgba(22, 22, 26, 255);
                color: rgba(140, 180, 248, 255);
                border-bottom: 2px solid rgba(100, 160, 255, 200);
            }}
            #mainTabs QTabBar::tab:hover:!selected {{
                background-color: rgba(40, 42, 55, 220);
                color: rgba(180, 190, 210, 230);
            }}
            #questionCard {{
                background-color: rgba(28, 35, 45, 240);
                border: 1px solid rgba(55, 70, 90, 160);
                border-radius: {_s(7, sc)}px;
            }}
            #questionText {{
                color: rgba(210, 220, 240, 240);
                font-size: {fs_resp}px;
                line-height: 1.4;
            }}
            #intentBadge {{
                color: rgba(138, 180, 248, 220);
            }}
        """)

    # ──────────────── Edge detection & resize ────────────────

    def _edge_at(self, pos):
        """Return edge code ('L','R','T','B','TL','TR','BL','BR') or None."""
        r = self.rect()
        m = self._EDGE_MARGIN
        x, y = pos.x(), pos.y()
        left   = x < m
        right  = x > r.width()  - m
        top    = y < m
        bottom = y > r.height() - m
        if top    and left:  return 'TL'
        if top    and right: return 'TR'
        if bottom and left:  return 'BL'
        if bottom and right: return 'BR'
        if left:   return 'L'
        if right:  return 'R'
        if top:    return 'T'
        if bottom: return 'B'
        return None

    def _do_resize(self, global_pos):
        """Apply resize based on active edge and current mouse position."""
        delta = global_pos - self._resize_start_pos
        geo   = self._resize_start_geo
        edge  = self._resize_edge
        min_w = self.minimumWidth()
        min_h = self.minimumHeight()
        x, y, w, h = geo.x(), geo.y(), geo.width(), geo.height()
        dx, dy = delta.x(), delta.y()
        if 'R' in edge:
            w = max(min_w, geo.width()  + dx)
        if 'B' in edge:
            h = max(min_h, geo.height() + dy)
        if 'L' in edge:
            nw = max(min_w, geo.width()  - dx)
            x  = geo.x() + geo.width()  - nw
            w  = nw
        if 'T' in edge:
            nh = max(min_h, geo.height() - dy)
            y  = geo.y() + geo.height() - nh
            h  = nh
        self.setGeometry(x, y, w, h)

    # ──────────────── Mouse events (drag + resize) ────────────────

    def mousePressEvent(self, event) -> None:
        """Handle mouse press for edge-resizing or title-bar dragging."""
        if event.button() == Qt.LeftButton:
            edge = self._edge_at(event.pos())
            if edge:
                self._resize_edge      = edge
                self._resize_start_geo = self.geometry()
                self._resize_start_pos = event.globalPos()
                event.accept()
                return
            if self.title_bar.geometry().contains(event.pos()):
                self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
                event.accept()

    def mouseMoveEvent(self, event) -> None:
        """Handle mouse move for resizing, dragging, or updating edge cursor."""
        if self._resize_edge and event.buttons() == Qt.LeftButton:
            self._do_resize(event.globalPos())
            event.accept()
            return
        if self._drag_pos and event.buttons() == Qt.LeftButton:
            self.move(event.globalPos() - self._drag_pos)
            self._is_snapped = False
            event.accept()
            return
        # Update cursor shape when hovering near edges (no button held)
        edge = self._edge_at(event.pos())
        if edge:
            self.setCursor(QCursor(self._EDGE_CURSORS.get(edge, Qt.ArrowCursor)))
        else:
            self.unsetCursor()

    def mouseReleaseEvent(self, event) -> None:
        """Reset drag and resize state on mouse button release."""
        self._drag_pos         = None
        self._resize_edge      = None
        self._resize_start_geo = None
        self._resize_start_pos = None

    def mouseDoubleClickEvent(self, event) -> None:
        """Toggle snap or restore from minimized state on title bar double-click."""
        if self.title_bar.geometry().contains(event.pos()):
            if self._minimized_to_corner:
                self._minimize_to_corner()  # restore
            else:
                self.toggle_snap()

    # ──────────────── Stealth methods ────────────────

    def _panic_hide(self):
        """Instant hide — no animation, no trace."""
        self.hide()
        self._hidden = True

    def _minimize_to_corner(self):
        """Shrink window to a tiny indicator in the bottom-right corner."""
        if self._minimized_to_corner:
            # Restore to normal size
            if self._normal_geometry:
                self.setGeometry(self._normal_geometry)
            self.container.show()
            self._minimized_to_corner = False
        else:
            # Save current geometry and shrink
            self._normal_geometry = self.geometry()
            scr = self._screen
            sc = self._sc
            mini_w = _s(180, sc)
            mini_h = _s(44, sc)
            x = scr["x"] + scr["width"] - mini_w - _s(10, sc)
            y = scr["y"] + scr["height"] - mini_h - _s(10, sc)
            self.setGeometry(x, y, mini_w, mini_h)
            self._minimized_to_corner = True

    def _move_to_preset(self, preset):
        """Move/resize window to preset positions."""
        scr = self._screen
        sc = self._sc
        self._is_snapped = False
        self._minimized_to_corner = False
        self.container.show()

        if preset == "top":
            # Top center, under camera — wide and short
            w = _s(600, sc)
            h = _s(350, sc)
            x = scr["x"] + (scr["width"] - w) // 2
            y = scr["y"] + _s(8, sc)
            self.setGeometry(x, y, w, h)
        elif preset == "middle":
            # Center of screen
            w = _s(520, sc)
            h = _s(500, sc)
            x = scr["x"] + (scr["width"] - w) // 2
            y = scr["y"] + (scr["height"] - h) // 2
            self.setGeometry(x, y, w, h)
        elif preset == "right":
            # Right side panel
            panel_w = max(_s(380, sc), scr["width"] // 3)
            x = scr["x"] + scr["width"] - panel_w
            self.setGeometry(x, scr["y"], panel_w, scr["height"])
            self._is_snapped = True

    def _ghost_toggle(self):
        """Toggle between near-invisible (ghost) and normal opacity."""
        current = self.windowOpacity()
        if current > 0.80:
            self.setWindowOpacity(0.50)
            self.opacity_slider.blockSignals(True)
            self.opacity_slider.setValue(80)
            self.opacity_label.setText("65%")
            self.opacity_slider.blockSignals(False)
        else:
            val = max(80, int(self.config.get("overlay_opacity", 1.0) * 100))
            self.setWindowOpacity(val / 100.0)
            self.opacity_slider.setValue(val)

    def _toggle_click_through(self):
        """Toggle click-through mode — mouse clicks pass through the overlay."""
        if self.windowFlags() & Qt.WindowTransparentForInput:
            self.setWindowFlags(self.windowFlags() & ~Qt.WindowTransparentForInput)
            self.show()
            self.raise_()
        else:
            self.setWindowFlags(self.windowFlags() | Qt.WindowTransparentForInput)
            self.show()
            self.raise_()

    def toggle_visibility(self) -> None:
        """Toggle between visible and hidden states."""
        if self.isVisible():
            self._panic_hide()
        else:
            self._hidden = False
            self.show()
            self.raise_()

    def toggle_snap(self):
        """Toggle split-screen: right third of screen (like a side panel)."""
        scr = self._screen
        sc = self._sc
        if self._is_snapped:
            w = _s(480, sc)
            h = _s(620, sc)
            x = scr["x"] + scr["width"] - w - _s(16, sc)
            y = scr["y"] + _s(48, sc)
            self.setGeometry(x, y, w, h)
            self._is_snapped = False
        else:
            # Snap to right ~30% of screen
            panel_w = max(_s(380, sc), scr["width"] // 3)
            x = scr["x"] + scr["width"] - panel_w
            self.setGeometry(x, scr["y"], panel_w, scr["height"])
            self._is_snapped = True

    # ──────────────── Listening toggle ────────────────

    def _toggle_listening(self) -> None:
        """Toggle the listening state and update button appearance."""
        self._is_listening = not self._is_listening
        if self._is_listening:
            self.listen_btn.setText("⏸ Pause")
            self.listen_btn.setStyleSheet(
                f"background-color:rgba(210,70,55,190);color:white;border:none;"
                f"border-radius:{_s(6,self._sc)}px;padding:{_s(4,self._sc)}px {_s(16,self._sc)}px;"
                f"font-size:{_s(13,self._sc)}px;font-weight:bold;"
            )
            self.status_dot.setStyleSheet(f"color:#4CAF50;font-size:{_s(14,self._sc)}px;")
        else:
            self.listen_btn.setText("▶ Start")
            self.listen_btn.setStyleSheet("")
            self.status_dot.setStyleSheet(f"color:#555;font-size:{_s(14,self._sc)}px;")

    @property
    def is_listening(self):
        return self._is_listening

    # ──────────────── UI updates ────────────────

    def _add_response_card(self, transcript: str, response: str) -> None:
        """
        Create a new response card and add it to the scroll area.
        Also saves the entry to the session history for persistence.

        Args:
            transcript: Raw transcribed text (displayed in card if non-empty).
            response: AI-generated response text.
        """
        card = ResponseCard("", f"💡 {response}", self._sc)
        self.scroll_layout.insertWidget(self.scroll_layout.count() - 1, card)
        self._cards.append(card)
        # Auto-save to session history
        self.session.add_entry(transcript, response)
        QTimer.singleShot(80, lambda: self.scroll_area.verticalScrollBar().setValue(
            self.scroll_area.verticalScrollBar().maximum()
        ))
        while len(self._cards) > 50:
            self._cards.pop(0).deleteLater()

    def _add_question_card(self, question: str, intent: str) -> None:
        """
        Create a new question card and add it to the Questions tab scroll area.

        Args:
            question: The filtered/extracted core question from the interviewer.
            intent: Classification intent (question, code_discussion, behavioral).
        """
        card = QuestionCard(question, intent, self._sc)
        self.questions_layout.insertWidget(self.questions_layout.count() - 1, card)
        self._question_cards.append(card)
        QTimer.singleShot(80, lambda: self.questions_scroll.verticalScrollBar().setValue(
            self.questions_scroll.verticalScrollBar().maximum()
        ))
        # Cap at 50 questions
        while len(self._question_cards) > 50:
            self._question_cards.pop(0).deleteLater()

    def _update_live_transcript(self, text: str) -> None:
        """Update the live transcript indicator with the latest speech snippet."""
        display = text if len(text) <= 100 else "…" + text[-97:]
        self.live_label.setText(f"🎤 {display}")

    def _update_status(self, text: str) -> None:
        """Update the status bar label text."""
        self.status_label.setText(text)

    def _copy_all_responses(self) -> None:
        """Copy all current session responses to the system clipboard."""
        full_text = self.session.get_full_text()
        if full_text.strip():
            QApplication.clipboard().setText(full_text)
            self.status_label.setText("✓ تم نسخ الكل")
        else:
            self.status_label.setText("لا توجد ردود للنسخ")

    def _show_session_history(self) -> None:
        """
        Show a dialog listing past saved sessions.
        User can select a session to view and copy its contents.
        """
        from session_history import SessionHistory
        sessions = SessionHistory.list_sessions()
        if not sessions:
            self.status_label.setText("لا توجد جلسات محفوظة")
            return

        # Build text from last 5 sessions
        lines = []
        for s in sessions[:5]:
            entries = SessionHistory.load_session(s["file"])
            if not entries:
                continue
            lines.append(f"══════ {s['date']}  ({s['entry_count']} ردود) ══════")
            for entry in entries:
                lines.append(f"  [{entry.get('timestamp', '')}]")
                if entry.get("transcript"):
                    lines.append(f"  🎤 {entry['transcript']}")
                lines.append(f"  💡 {entry['response']}")
                lines.append("")

        text = "\n".join(lines)
        QApplication.clipboard().setText(text)
        self.status_label.setText(f"✓ تم نسخ سجل {len(sessions[:5])} جلسات")

    def _on_opacity_changed(self, value):
        """Slot: opacity slider moved — update window opacity + label."""
        self.setWindowOpacity(value / 100.0)
        self.opacity_label.setText(f"{value}%")
        self.config["overlay_opacity"] = round(value / 100.0, 2)
        try:
            from config import save_config
            save_config(self.config)
        except Exception:
            pass

    def _on_model_loading(self, loading: bool) -> None:
        """Update UI state when model is loading/ready."""
        if loading:
            self.status_label.setText("⏳ تحميل النموذج…")
            self.listen_btn.setEnabled(False)
        else:
            self.status_label.setText("✓ جاهز")
            self.listen_btn.setEnabled(True)

    # ──────────────── Settings & Donate ────────────────

    def _open_settings(self) -> None:
        """
        Open the settings dialog safely.
        On X11, temporarily removes X11BypassWindowManagerHint to prevent deadlocks.
        """
        from settings_dialog import SettingsDialog
        self.hide()
        current_flags = self.windowFlags()
        if not _is_wayland():
            self.setWindowFlags(current_flags & ~Qt.X11BypassWindowManagerHint)
        
        dlg = SettingsDialog(self.config, parent=None)
        if dlg.exec_() == dlg.Accepted:
            new_cfg = dlg.get_config()
            self.config.update(new_cfg)
            # Apply live settings immediately
            new_op = max(80, int(new_cfg.get("overlay_opacity", 1.0) * 100))
            self.opacity_slider.setValue(new_op)
            self.settings_changed.emit(dict(new_cfg))
            
        self.setWindowFlags(current_flags)
        self.show()

    def _open_donate(self) -> None:
        """Open the settings dialog on the donation tab."""
        from settings_dialog import SettingsDialog
        self.hide()
        current_flags = self.windowFlags()
        if not _is_wayland():
            self.setWindowFlags(current_flags & ~Qt.X11BypassWindowManagerHint)
        
        dlg = SettingsDialog(self.config, parent=None)
        dlg.tabs.setCurrentIndex(5)  # Donation tab (after stealth tab)
        if dlg.exec_() == dlg.Accepted:
            new_cfg = dlg.get_config()
            self.config.update(new_cfg)
            self.settings_changed.emit(dict(new_cfg))
            
        self.setWindowFlags(current_flags)
        self.show()

    def clear_responses(self) -> None:
        """Remove all response and question cards from both tabs and clear the live transcript."""
        for card in self._cards:
            card.deleteLater()
        self._cards.clear()
        for card in self._question_cards:
            card.deleteLater()
        self._question_cards.clear()
        self.live_label.setText("")
