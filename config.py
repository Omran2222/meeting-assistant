"""
PhantomEar — Configuration
Loads from .env file with python-dotenv.
Stealth meeting AI assistant config management.
"""
import os
import json

from dotenv import load_dotenv

# Load .env from project root
_PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_PROJECT_DIR, ".env"))

# Config & data paths — use "phantomear" for stealth branding
CONFIG_DIR = os.path.expanduser("~/.config/phantomear")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")

# Legacy path for migration
_LEGACY_CONFIG_PATH = os.path.expanduser("~/.config/meeting-assistant/config.json")

DEFAULT_SYSTEM_PROMPT = (
    "أنت مساعد مقابلات تقنية خبير. مهمتك: استمع للسؤال واجب عنه بدقة ووضوح.\n\n"
    "قواعد صارمة:\n"
    "1. ركّز على آخر سؤال أو طلب تقني وارد — تجاهل الكلام العام والثرثرة.\n"
    "2. اكتب ردّك بالعربي — المصطلحات التقنية تُكتب بالتعريب الصوتي.\n"
    "   أمثلة: API=إيه بي آي، thread=ثريد، deployment=ديبلويمنت، backend=باك إند.\n"
    "3. الشكل الثابت للرد:\n"
    "   السؤال: [السؤال بجملة واحدة واضحة]\n"
    "   الإجابة:\n"
    "   • [نقطة 1 — مباشرة وتقنية مع شرح مختصر]\n"
    "   • [نقطة 2 — توضيح إضافي أو مثال عملي]\n"
    "   • [نقطة 3 — إذا لزم الأمر]\n"
    "4. اجعل كل نقطة واضحة وكافية لتقديم إجابة مقنعة في مقابلة.\n"
    "5. لا تختصر لدرجة فقدان المعنى — أعط إجابة شاملة لكن بدون حشو.\n"
    "6. إذا كان السؤال عن كود أو مثال، أعط مثالاً عملياً مختصراً.\n"
    "7. إذا كان الكلام ضوضاء أو ثرثرة بلا محتوى تقني: أجب بـ SKIP فقط."
)

DEFAULT_CONFIG = {
    "ai_backend": os.getenv("AI_BACKEND", "openai"),
    "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
    "openai_model": os.getenv("OPENAI_MODEL", "gpt-4o"),
    "gemini_api_key": os.getenv("GEMINI_API_KEY", ""),
    "gemini_model": os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
    "ollama_url": os.getenv("OLLAMA_URL", "http://localhost:11434"),
    "ollama_model": os.getenv("OLLAMA_MODEL", "llama3"),
    "stt_backend": os.getenv("STT_BACKEND", "openai_api"),
    "whisper_model": os.getenv("WHISPER_MODEL", "large-v3"),
    "app_language": os.getenv("APP_LANGUAGE", "en"),
    "language": os.getenv("LANGUAGE", "ar"),
    "audio_source": os.getenv("AUDIO_SOURCE", "auto"),
    "chunk_duration": int(os.getenv("CHUNK_DURATION", "7")),
    "overlay_opacity": 1.0,
    "font_size": 13,
    "theme": "dark",
    "system_prompt": DEFAULT_SYSTEM_PROMPT,
    "first_run": True,
    "stealth_mode": True,
    "process_disguise": True,
    "screen_share_evasion": True,
    "anti_screenshot": True,
    "donation_paypal": "https://paypal.me/omran2222",
    "donation_kofi": "https://ko-fi.com/YOUR_KOFI",
    "donation_iban": "",
}


def load_config() -> dict:
    """
    Load configuration from disk, merging with defaults for any missing keys.
    Migrates from legacy meeting-assistant config path if present.
    Resets system_prompt if it contains personal data from older versions.
    """
    os.makedirs(CONFIG_DIR, exist_ok=True)

    # Migrate from legacy path if new config doesn't exist yet
    if not os.path.exists(CONFIG_PATH) and os.path.exists(_LEGACY_CONFIG_PATH):
        import shutil
        shutil.copy2(_LEGACY_CONFIG_PATH, CONFIG_PATH)

    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r") as f:
            saved = json.load(f)
        config = {**DEFAULT_CONFIG, **saved}
        cv_markers = ["وادي طيبة", "Aliens vs Robots", "جامعة طيبة", "سيرة المستخدم"]
        saved_prompt = config.get("system_prompt", "")
        if any(marker in saved_prompt for marker in cv_markers):
            config["system_prompt"] = DEFAULT_SYSTEM_PROMPT
    else:
        config = DEFAULT_CONFIG.copy()
        save_config(config)
    return config


def save_config(config: dict) -> None:
    """Persist configuration dictionary to JSON file on disk."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
