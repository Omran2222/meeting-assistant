#!/usr/bin/env python3
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Pango
import os
import subprocess
import signal
from pathlib import Path
import threading
from app import ai_client
from app import config

TRANSCRIPT_PATH = Path(os.environ.get("TRANSCRIPT_FILE", str(Path(__file__).resolve().parent.parent / "transcripts" / "transcript.txt")))
SCRIPT_PATH = Path(__file__).resolve().parent.parent / "meeting_transcribe.py"
CONFIG_PATH = Path.home() / ".config" / "meeting-assistant"
CONFIG_PATH.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = CONFIG_PATH / "config.json"

# ---------------------------------------------------------------------------
# CSS — solid dark theme, large readable text, big buttons
# ---------------------------------------------------------------------------
CSS = b"""
window {
    background-color: #1e1e2e;
}
/* Toolbar area */
.toolbar {
    background-color: #2b2b3d;
    padding: 8px;
}
/* All buttons */
button {
    background-image: none;
    background-color: #3a3a5c;
    color: #e0e0ff;
    border: 1px solid #555577;
    border-radius: 6px;
    padding: 10px 20px;
    font-size: 15px;
    font-weight: bold;
    min-height: 38px;
}
button:hover {
    background-color: #50508a;
}
button:active {
    background-color: #6a6ab0;
}
button.recording {
    background-color: #c0392b;
    color: #ffffff;
    border-color: #e74c3c;
}
button.recording:hover {
    background-color: #e74c3c;
}
/* Text views */
textview, textview text {
    background-color: #262637;
    color: #dcdcf0;
    font-size: 14px;
}
/* Entry */
entry {
    background-color: #2e2e44;
    color: #dcdcf0;
    border: 1px solid #555577;
    border-radius: 4px;
    padding: 8px;
    font-size: 14px;
    min-height: 36px;
}
/* Labels */
label {
    color: #c8c8e0;
    font-size: 14px;
}
/* Scale slider */
scale {
    min-height: 28px;
}
scale trough {
    background-color: #3a3a5c;
    min-height: 8px;
    border-radius: 4px;
}
scale highlight {
    background-color: #7289da;
    border-radius: 4px;
}
scale slider {
    background-color: #9aabef;
    min-width: 20px;
    min-height: 20px;
    border-radius: 10px;
}
/* Scrollbar */
scrollbar slider {
    background-color: #555577;
    border-radius: 4px;
    min-width: 8px;
}
scrollbar slider:hover {
    background-color: #7289da;
}
/* Status bar */
.status-bar {
    background-color: #2b2b3d;
    padding: 4px 10px;
}
.status-bar label {
    color: #8888aa;
    font-size: 12px;
}
"""


def load_config():
    try:
        import json
        if CONFIG_FILE.exists():
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def save_config(cfg):
    try:
        import json
        CONFIG_FILE.write_text(json.dumps(cfg), encoding="utf-8")
    except Exception:
        pass


class MainWindow(Gtk.Window):
    def __init__(self):
        cfg = load_config()
        width = cfg.get("width", 900)
        height = cfg.get("height", 650)
        opacity = cfg.get("opacity", 1.0)

        Gtk.Window.__init__(self, title="Meeting Assistant — مساعد الاجتماعات")
        self.set_default_size(width, height)
        self.set_opacity(opacity)

        # Apply CSS
        style_provider = Gtk.CssProvider()
        style_provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            style_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        self._transcribe_proc = None  # subprocess for transcription script

        # ── Main vertical layout ──
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(vbox)

        # ── Toolbar ──
        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        toolbar.get_style_context().add_class("toolbar")
        toolbar.set_margin_start(6)
        toolbar.set_margin_end(6)
        vbox.pack_start(toolbar, False, False, 0)

        # Transcription toggle button
        self.btn_transcribe = Gtk.Button(label="بدء التفريغ")
        self.btn_transcribe.set_tooltip_text("تشغيل / إيقاف سكربت التفريغ الصوتي")
        self.btn_transcribe.set_image(Gtk.Image.new_from_icon_name("media-playback-start", Gtk.IconSize.BUTTON))
        self.btn_transcribe.set_always_show_image(True)
        self.btn_transcribe.connect("clicked", self.on_toggle_transcription)
        toolbar.pack_start(self.btn_transcribe, False, False, 0)

        btn_refresh = Gtk.Button(label="تحديث")
        btn_refresh.set_tooltip_text("إعادة تحميل النص من الملف")
        btn_refresh.set_image(Gtk.Image.new_from_icon_name("view-refresh", Gtk.IconSize.BUTTON))
        btn_refresh.set_always_show_image(True)
        btn_refresh.connect("clicked", self.on_refresh)
        toolbar.pack_start(btn_refresh, False, False, 0)

        btn_clear = Gtk.Button(label="مسح")
        btn_clear.set_tooltip_text("مسح ملف التفريغ الحالي")
        btn_clear.set_image(Gtk.Image.new_from_icon_name("edit-clear", Gtk.IconSize.BUTTON))
        btn_clear.set_always_show_image(True)
        btn_clear.connect("clicked", self.on_clear_transcript)
        toolbar.pack_start(btn_clear, False, False, 0)

        btn_analyze = Gtk.Button(label="حلل الملف")
        btn_analyze.set_tooltip_text("تحليل ذكي للنص باستخدام OpenAI")
        btn_analyze.set_image(Gtk.Image.new_from_icon_name("system-search", Gtk.IconSize.BUTTON))
        btn_analyze.set_always_show_image(True)
        btn_analyze.connect("clicked", self.on_analyze)
        toolbar.pack_start(btn_analyze, False, False, 0)

        # API key button
        btn_key = Gtk.Button(label="مفتاح")
        btn_key.set_tooltip_text("أدخل مفتاح OpenAI")
        btn_key.set_image(Gtk.Image.new_from_icon_name("dialog-password", Gtk.IconSize.BUTTON))
        btn_key.set_always_show_image(True)
        btn_key.connect("clicked", self.on_set_api_key)
        toolbar.pack_start(btn_key, False, False, 0)

        # Disable analyze if OpenAI API key is not configured
        try:
            if not config.OPENAI_API_KEY:
                btn_analyze.set_sensitive(False)
                btn_analyze.set_tooltip_text("مفتاح OpenAI غير معرف. ضع OPENAI_API_KEY في .env أو كمتغير بيئة.")
        except Exception:
            pass

        # Spacer
        toolbar.pack_start(Gtk.Box(), True, True, 0)

        # Opacity control
        lbl_opacity = Gtk.Label(label="شفافية")
        toolbar.pack_start(lbl_opacity, False, False, 0)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.5, 1.0, 0.01)
        scale.set_value(opacity)
        scale.set_size_request(140, -1)
        scale.set_draw_value(False)
        scale.connect("value-changed", self.on_opacity_changed)
        toolbar.pack_start(scale, False, False, 0)

        # ── Paned view: left transcript, right chat ──
        paned = Gtk.Paned.new(Gtk.Orientation.HORIZONTAL)
        paned.set_position(int(width * 0.55))
        vbox.pack_start(paned, True, True, 0)

        # ── Left: Transcript ──
        left_frame = Gtk.Frame(label="النص المباشر")
        left_frame.set_margin_start(6)
        left_frame.set_margin_top(6)
        left_frame.set_margin_bottom(6)
        paned.add1(left_frame)

        self.transcript_view = Gtk.TextView()
        self.transcript_view.set_editable(False)
        self.transcript_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.transcript_view.set_left_margin(10)
        self.transcript_view.set_right_margin(10)
        self.transcript_view.set_top_margin(8)
        self.transcript_view.set_bottom_margin(8)
        self.transcript_buffer = self.transcript_view.get_buffer()
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(self.transcript_view)
        left_frame.add(scrolled)

        # ── Right: Chat ──
        right_frame = Gtk.Frame(label="المحادثة")
        right_frame.set_margin_end(6)
        right_frame.set_margin_top(6)
        right_frame.set_margin_bottom(6)
        paned.add2(right_frame)

        right_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        right_box.set_margin_start(4)
        right_box.set_margin_end(4)
        right_box.set_margin_top(4)
        right_box.set_margin_bottom(4)
        right_frame.add(right_box)

        self.chat_display = Gtk.TextView()
        self.chat_display.set_editable(False)
        self.chat_display.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.chat_display.set_left_margin(10)
        self.chat_display.set_right_margin(10)
        self.chat_display.set_top_margin(8)
        self.chat_display.set_bottom_margin(8)
        self.chat_buffer = self.chat_display.get_buffer()
        chat_scrolled = Gtk.ScrolledWindow()
        chat_scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        chat_scrolled.add(self.chat_display)
        right_box.pack_start(chat_scrolled, True, True, 0)

        # Chat input row
        entry_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text("اكتب سؤالك هنا ثم اضغط إرسال…")
        self.entry.connect("activate", self.on_send_question)  # Enter key
        self.btn_send = Gtk.Button(label="إرسال")
        btn_send.set_image(Gtk.Image.new_from_icon_name("mail-send", Gtk.IconSize.BUTTON))
        btn_send.set_always_show_image(True)
        self.btn_send.connect("clicked", self.on_send_question)
        # Disable chat input if OpenAI API key is missing
        try:
            if not config.OPENAI_API_KEY:
                self.entry.set_sensitive(False)
                self.btn_send.set_sensitive(False)
                self.entry.set_placeholder_text("المحادثة تتطلب مفتاح OpenAI في .env")
        except Exception:
            pass
        entry_box.pack_start(self.entry, True, True, 0)
        entry_box.pack_start(self.btn_send, False, False, 0)
        right_box.pack_start(entry_box, False, False, 0)

        # ── Status bar ──
        status_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        status_bar.get_style_context().add_class("status-bar")
        self.status_label = Gtk.Label(label="التفريغ: متوقف")
        self.status_label.set_halign(Gtk.Align.START)
        status_bar.pack_start(self.status_label, True, True, 0)
        vbox.pack_start(status_bar, False, False, 0)

        # ── Initial load ──
        self.on_refresh(None)

        # File watcher: auto-reload when transcript file changes
        try:
            self._transcript_mtime = TRANSCRIPT_PATH.stat().st_mtime
        except Exception:
            self._transcript_mtime = 0
        GLib.timeout_add_seconds(1, self._check_transcript_update)

        self.connect("destroy", self.on_destroy)

    # ── Transcription script control ──
    def on_toggle_transcription(self, _):
        if self._transcribe_proc and self._transcribe_proc.poll() is None:
            # Running → stop it
            self._transcribe_proc.send_signal(signal.SIGINT)
            try:
                self._transcribe_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._transcribe_proc.kill()
            self._transcribe_proc = None
            self.btn_transcribe.set_label("بدء التفريغ")
            self.btn_transcribe.set_image(Gtk.Image.new_from_icon_name("media-playback-start", Gtk.IconSize.BUTTON))
            self.btn_transcribe.get_style_context().remove_class("recording")
            self.status_label.set_text("التفريغ: متوقف")
        else:
            # Not running → start it
            import sys
            env = os.environ.copy()
            self._transcribe_proc = subprocess.Popen(
                [sys.executable, str(SCRIPT_PATH)],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.btn_transcribe.set_label("إيقاف التفريغ")
            self.btn_transcribe.set_image(Gtk.Image.new_from_icon_name("media-playback-stop", Gtk.IconSize.BUTTON))
            self.btn_transcribe.get_style_context().add_class("recording")
            self.status_label.set_text("التفريغ: يعمل…")

    def on_refresh(self, _):
        text = ai_client.read_transcript(TRANSCRIPT_PATH)
        self.transcript_buffer.set_text(text)
        # Auto-scroll to bottom
        end_iter = self.transcript_buffer.get_end_iter()
        self.transcript_view.scroll_to_iter(end_iter, 0.0, True, 0.0, 1.0)

    def on_clear_transcript(self, _):
        try:
            TRANSCRIPT_PATH.unlink(missing_ok=True)
        except Exception:
            pass
        # Ensure the file exists for other parts of the app
        try:
            TRANSCRIPT_PATH.write_text("", encoding="utf-8")
        except Exception:
            pass
        self.transcript_buffer.set_text("")
        self.status_label.set_text("تم مسح النص.")

    def on_set_api_key(self, _):
        dialog = Gtk.Dialog(title="أدخل مفتاح OpenAI", transient_for=self, flags=0)
        dialog.add_button(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL)
        dialog.add_button(Gtk.STOCK_OK, Gtk.ResponseType.OK)
        dialog.set_default_size(400, 100)
        box = dialog.get_content_area()
        entry = Gtk.Entry()
        entry.set_placeholder_text("ضع مفتاح OpenAI هنا...")
        entry.set_visibility(False)
        box.pack_start(entry, True, True, 10)
        dialog.show_all()
        resp = dialog.run()
        if resp == Gtk.ResponseType.OK:
            val = entry.get_text().strip()
            try:
                from app import config
                config.set_api_key(val)
                # enable analyze and chat inputs
                try:
                    # find analyze button by name not stored; simpler: set sensitives directly
                    self.btn_transcribe.set_sensitive(True)
                except Exception:
                    pass
                try:
                    self.entry.set_sensitive(True)
                    self.btn_send.set_sensitive(True)
                    self.btn_send.set_sensitive(True)
                except Exception:
                    pass
                self.status_label.set_text("مفتاح OpenAI تم حفظه.")
            except Exception:
                self.status_label.set_text("فشل حفظ المفتاح.")
        dialog.destroy()

    def _check_transcript_update(self):
        try:
            mtime = TRANSCRIPT_PATH.stat().st_mtime
        except Exception:
            mtime = 0
        if mtime != getattr(self, "_transcript_mtime", 0):
            self._transcript_mtime = mtime
            GLib.idle_add(self.on_refresh, None)
        # Also check if transcription process died
        if self._transcribe_proc and self._transcribe_proc.poll() is not None:
            self._transcribe_proc = None
            GLib.idle_add(self._reset_transcribe_button)
        return True

    def _reset_transcribe_button(self):
        self.btn_transcribe.set_label("بدء التفريغ")
        self.btn_transcribe.set_image(Gtk.Image.new_from_icon_name("media-playback-start", Gtk.IconSize.BUTTON))
        self.btn_transcribe.get_style_context().remove_class("recording")
        self.status_label.set_text("التفريغ: متوقف")

    def on_analyze(self, _):
        self.append_chat("system", "⏳ جارٍ تحليل الملف…")
        def job():
            resp = ai_client.analyze_transcript(TRANSCRIPT_PATH)
            GLib.idle_add(self.append_chat, "assistant", resp)
        threading.Thread(target=job, daemon=True).start()

    def on_send_question(self, _):
        q = self.entry.get_text().strip()
        if not q:
            return
        self.append_chat("user", q)
        self.entry.set_text("")
        def job():
            resp = ai_client.ask_question(TRANSCRIPT_PATH, q)
            GLib.idle_add(self.append_chat, "assistant", resp)
        threading.Thread(target=job, daemon=True).start()

    def append_chat(self, role, text):
        end_iter = self.chat_buffer.get_end_iter()
        if role == "user":
            self.chat_buffer.insert(end_iter, f"\nأنت: {text}\n")
        elif role == "assistant":
            self.chat_buffer.insert(end_iter, f"\nالمحلل: {text}\n")
        else:
            self.chat_buffer.insert(end_iter, f"\n{text}\n")
        # Auto-scroll chat
        end_iter = self.chat_buffer.get_end_iter()
        self.chat_display.scroll_to_iter(end_iter, 0.0, True, 0.0, 1.0)

    def on_opacity_changed(self, scale):
        val = scale.get_value()
        self.set_opacity(val)
        cfg = load_config()
        cfg["opacity"] = val
        save_config(cfg)

    def on_destroy(self, _):
        # Stop transcription if running
        if self._transcribe_proc and self._transcribe_proc.poll() is None:
            self._transcribe_proc.send_signal(signal.SIGINT)
            try:
                self._transcribe_proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._transcribe_proc.kill()
        # Save size
        w, h = self.get_size()
        cfg = load_config()
        cfg["width"] = w
        cfg["height"] = h
        save_config(cfg)


def main():
    win = MainWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
