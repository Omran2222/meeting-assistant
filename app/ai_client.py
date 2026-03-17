import os
from pathlib import Path
import json
import requests
from dotenv import load_dotenv

# Load .env automatically so the GUI works without extra shell setup
load_dotenv()

API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
CHAT_MODEL = os.environ.get("TRANSCRIPT_CHAT_MODEL", "gpt-4o-mini")

if not API_KEY:
    # allow the GUI to handle missing key
    pass

OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"

# Build safe headers; only include Authorization when a key exists
HEADERS = {"Content-Type": "application/json"}
if API_KEY:
    HEADERS["Authorization"] = f"Bearer {API_KEY}"

SYSTEM_PROMPT = (
    "أنت مساعد ذكي مخصص لتحليل نصوص التفريغ الصوتي المكتوبة باللغة العربية. "
    "اقرأ النص المرفق ثم أجب عن الأسئلة أو اعط ملخصًا مرتبًا ومنظماً. "
)


def read_transcript(path: Path) -> str:
    try:
        import fcntl
        with open(path, "r", encoding="utf-8") as fh:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_SH)
            except Exception:
                pass
            text = fh.read()
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except Exception:
                pass
        return text
    except FileNotFoundError:
        return ""


def analyze_transcript(path: Path) -> str:
    text = read_transcript(path)
    if not text.strip():
        return "لا يوجد نص في الملف للتحليل."

    # keep prompt short if transcript is large
    user_msg = (
        "اقرأ النص التالي ثم اعطني ملخصاً مرتباً من 5-10 نقاط وإذا وجدت مصطلحات إنجليزية، ضعها بين أقواس كما هي،"
        " ثم اقترح 3 نقاط عمل.\n\n" + text
    )

    payload = {
        "model": CHAT_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        "max_tokens": 800,
        "temperature": 0.2,
    }

    # Ensure API key is configured
    if not API_KEY:
        return "مفتاح OpenAI غير معرف. ضع OPENAI_API_KEY في ملف .env أو كمتغير بيئة."

    try:
        r = requests.post(OPENAI_CHAT_URL, headers=HEADERS, json=payload, timeout=60)
        if r.status_code == 200:
            j = r.json()
            return j["choices"][0]["message"]["content"].strip()
        elif r.status_code in (401, 403):
            return f"خطأ مصادقة OpenAI ({r.status_code}). تحقق من مفتاح API الخاص بك."
        else:
            return f"حدث خطأ في واجهة OpenAI: {r.status_code} — {r.text}"
    except Exception as e:
        return f"خطأ عند الاتصال بواجهة OpenAI: {e}"


def ask_question(path: Path, question: str) -> str:
    text = read_transcript(path)
    if not text.strip():
        return "لا يوجد نص في الملف."

    user_msg = (
        "هذا نص التفريغ الكامل:\n\n" + text + "\n\nالسؤال: " + question
    )
    payload = {
        "model": CHAT_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        "max_tokens": 400,
        "temperature": 0.2,
    }
    # Ensure API key is configured
    if not API_KEY:
        return "مفتاح OpenAI غير معرف. ضع OPENAI_API_KEY في ملف .env أو كمتغير بيئة."

    try:
        r = requests.post(OPENAI_CHAT_URL, headers=HEADERS, json=payload, timeout=60)
        if r.status_code == 200:
            j = r.json()
            return j["choices"][0]["message"]["content"].strip()
        elif r.status_code in (401, 403):
            return f"خطأ مصادقة OpenAI ({r.status_code}). تحقق من مفتاح API الخاص بك."
        else:
            return f"حدث خطأ في واجهة OpenAI: {r.status_code} — {r.text}"
    except Exception as e:
        return f"خطأ عند الاتصال بواجهة OpenAI: {e}"
