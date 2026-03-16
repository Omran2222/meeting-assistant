"""
PhantomEar — AI-Powered Question Analyzer and Response Generator
Two-stage pipeline: classify intent → generate answer.
Supports OpenAI API, Google Gemini, and Ollama for local inference.
"""
import threading
import queue
import time
import json
import logging
import os

# Logger setup
LOG_DIR = os.path.expanduser("~/.local/share/phantomear/logs")
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger("ai_analyzer")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    _fh = logging.FileHandler(os.path.join(LOG_DIR, "ai_analyzer.log"), mode="w", encoding="utf-8")
    _fh.setLevel(logging.DEBUG)
    _fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(_fh)
    _ch = logging.StreamHandler()
    _ch.setLevel(logging.INFO)
    _ch.setFormatter(logging.Formatter("[AI] %(message)s"))
    logger.addHandler(_ch)


class AIAnalyzer:
    """
    Main application controller.
    Two-stage AI pipeline: classify intent → generate answer.
    Supports OpenAI, Gemini, and Ollama backends.
    """

    def __init__(self, config):
        """Initialize AIAnalyzer with config and dedup state."""
        self.config = config
        self.backend = config.get("ai_backend", "openai")
        self.response_queue = queue.Queue()
        self.running = False
        self._thread = None
        self._context = []
        self._max_context = 5
        self._last_response_text = ""  # dedup: prevent repeating same answer
        self._last_input_texts = []      # dedup: track recent inputs
        logger.info(f"AIAnalyzer init: backend={self.backend}, model={config.get('openai_model', 'N/A')}")

    def _classify_intent(self, text: str) -> dict:
        """
        Stage 1: Classify intent and extract the core question from raw transcript.
        Uses OpenAI or Gemini for classification. Returns dict with intent/core/lang.
        """
        classifier_prompt = (
            "You are a silent intent classifier for a live Arabic/English software engineering interview.\n"
            "The speaker may use ANY Arabic dialect: Egyptian (مصري), Saudi/Gulf (خليجي), Levantine (شامي), "
            "Moroccan (مغربي), or Modern Standard Arabic. Understand all dialects equally.\n"
            "The transcript may contain multiple sentences of conversation. "
            "Your job: identify ONLY the LAST technical question or request — ignore everything before it.\n"
            "Respond with ONLY a JSON object, no extra text.\n"
            "JSON schema: {\n"
            "  \"intent\": \"question\" | \"code_discussion\" | \"behavioral\" | \"noise\",\n"
            "  \"core\": \"<the last core question in one clear Arabic sentence>\",\n"
            "  \"lang\": \"ar\"\n"
            "}\n"
            "Rules:\n"
            "- intent=noise ONLY if transcript is purely greetings, filler, or chitchat with zero technical content.\n"
            "- intent=behavioral for soft-skill questions (e.g., teamwork, conflict resolution).\n"
            "- core must be the SINGLE LAST question, not a summary of everything.\n"
            "- Keep the full technical detail in 'core' — do NOT oversimplify.\n"
            "- Convert dialectal Arabic to clear Modern Standard Arabic in 'core' for clarity.\n"
            "- Transliterate ALL English technical terms into Arabic phonetics in 'core'.\n"
            "  Examples: API=إيه بي آي, thread=ثريد, deployment=ديبلويمنت, backend=باك إند, framework=فريمورك."
        )

        try:
            if self.backend == "gemini":
                raw_clf = self._gemini_chat(classifier_prompt, text, max_tokens=200, temperature=0.0)
            else:
                # Use OpenAI for classification (works for openai and ollama backends)
                import openai
                client = openai.OpenAI(api_key=self.config.get("openai_api_key", ""))
                model = self.config.get("openai_model", "gpt-4o")
                clf = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": classifier_prompt},
                        {"role": "user", "content": text},
                    ],
                    max_tokens=200,
                    temperature=0.0,
                )
                raw_clf = clf.choices[0].message.content.strip()

            # Strip markdown code fences if present
            if raw_clf.startswith("```"):
                raw_clf = raw_clf.split("```")[1]
                if raw_clf.startswith("json"):
                    raw_clf = raw_clf[4:]
            return json.loads(raw_clf)
        except Exception as e:
            logger.warning(f"Stage-1 classification failed ({e}), falling back to direct answer")
            return {"intent": "question", "core": text, "lang": "ar"}

    def _call_openai(self, text: str, core: str) -> str:
        """Stage 2 (OpenAI): Generate a focused answer for the cleaned core question."""
        import openai

        client = openai.OpenAI(api_key=self.config.get("openai_api_key", ""))
        model = self.config.get("openai_model", "gpt-4o")

        messages = [
            {"role": "system", "content": self.config.get("system_prompt", "")},
        ]
        for ctx in self._context[-5:]:
            messages.append({"role": "user", "content": ctx["input"]})
            if ctx.get("response"):
                messages.append({"role": "assistant", "content": ctx["response"]})

        messages.append({"role": "user", "content": core})

        try:
            resp = client.chat.completions.create(
                model=model,
                messages=messages,
                max_tokens=600,
                temperature=0.15,
                stream=False,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"OpenAI API error (stage 2): {e}")
            return f"⚠ AI Error: {str(e)[:100]}"

    def _gemini_chat(self, system: str, user: str, max_tokens: int = 600, temperature: float = 0.15) -> str:
        """Send a single-turn chat to Google Gemini API and return the text response."""
        import requests

        api_key = self.config.get("gemini_api_key", "")
        model = self.config.get("gemini_model", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

        payload = {
            "contents": [{"parts": [{"text": user}]}],
            "systemInstruction": {"parts": [{"text": system}]},
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature,
            },
        }

        resp = requests.post(url, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        candidates = data.get("candidates", [])
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            if parts:
                return parts[0].get("text", "").strip()
        return ""

    def _call_gemini(self, text: str, core: str) -> str:
        """Stage 2 (Gemini): Generate a focused answer for the cleaned core question."""
        # Build context-aware prompt
        context_lines = []
        for ctx in self._context[-5:]:
            context_lines.append(f"Q: {ctx['input']}")
            if ctx.get("response"):
                context_lines.append(f"A: {ctx['response']}")
        context_str = "\n".join(context_lines)

        system = self.config.get("system_prompt", "")
        user_msg = f"{context_str}\n\nQ: {core}" if context_str else core

        try:
            return self._gemini_chat(system, user_msg, max_tokens=600, temperature=0.15)
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            return f"⚠ Gemini Error: {str(e)[:100]}"

    def _call_ollama(self, text):
        """Call Ollama local API for response generation."""
        import requests

        url = f"{self.config.get('ollama_url', 'http://localhost:11434')}/api/chat"

        messages = [
            {"role": "system", "content": self.config.get("system_prompt", "")},
        ]

        for ctx in self._context[-self._max_context:]:
            messages.append({"role": "user", "content": f"[Meeting audio]: {ctx['input']}"})
            if ctx.get("response"):
                messages.append({"role": "assistant", "content": ctx["response"]})

        messages.append({"role": "user", "content": f"[Meeting audio]: {text}"})

        try:
            resp = requests.post(url, json={
                "model": self.config.get("ollama_model", "llama3"),
                "messages": messages,
                "stream": False,
            }, timeout=30)
            data = resp.json()
            return data.get("message", {}).get("content", "No response")
        except Exception as e:
            return f"⚠ Ollama Error: {str(e)[:100]}"

    def _is_duplicate_input(self, text):
        """Check if this input is too similar to recent inputs (dedup)."""
        import re
        # Extract core words: strip Arabic diacritics, punctuation, normalize whitespace
        def _normalize(t):
            t = t.strip().lower()
            t = re.sub(r'[\u064b-\u065f]', '', t)   # remove Arabic diacritics
            t = re.sub(r'[^\w\u0600-\u06ff\s]', ' ', t)  # keep alphanum + Arabic
            t = re.sub(r'\s+', ' ', t).strip()
            return t

        def _word_overlap(a, b):
            wa = set(a.split())
            wb = set(b.split())
            if not wa or not wb:
                return 0.0
            return len(wa & wb) / max(len(wa), len(wb))

        clean = _normalize(text)
        for prev in self._last_input_texts[-6:]:
            prev_clean = _normalize(prev)
            # Exact match
            if clean == prev_clean:
                return True
            # Substring containment
            shorter, longer = (clean, prev_clean) if len(clean) <= len(prev_clean) else (prev_clean, clean)
            if len(shorter) > 12 and shorter in longer:
                return True
            # High word overlap ≥ 80%
            if len(clean) > 20 and _word_overlap(clean, prev_clean) >= 0.80:
                return True
        return False

    def analyze(self, text):
        """
        Analyze transcribed text: classify intent, extract core question, generate response.
        Returns dict with input, response, core_question, intent, and timestamp.
        """
        if not text or len(text.strip()) < 8:
            logger.debug(f"Skipping short text: '{text}'")
            return None

        # Skip noise/filler that isn't useful
        noise = {"thank you", "thanks", "okay", "ok", "yes", "no", "yeah", "hmm",
                 "شكرا", "طيب", "اوكي", "نعم", "لا", "اها", "ممم", "تمام"}
        if text.strip().lower().rstrip(".!?") in noise:
            logger.debug(f"Skipping noise: '{text}'")
            return None

        # Dedup: skip if same/very similar input already processed recently
        if self._is_duplicate_input(text):
            logger.debug(f"Skipping duplicate input: '{text[:40]}...'")
            return None
        self._last_input_texts.append(text)
        if len(self._last_input_texts) > 10:
            self._last_input_texts = self._last_input_texts[-10:]

        logger.info(f"Analyzing: '{text[:60]}...'" if len(text) > 60 else f"Analyzing: '{text}'")

        # ── Stage 1: Classify intent & extract core question ──
        classified = self._classify_intent(text)
        intent = classified.get("intent", "question")
        core = classified.get("core", text)

        if intent == "noise":
            logger.debug(f"Stage-1 classified as noise: '{text[:40]}'")
            return None

        logger.debug(f"Stage-1: intent={intent}, core='{core[:60]}'")

        # ── Stage 2: Generate answer using configured backend ──
        if self.backend == "openai":
            response = self._call_openai(text, core)
        elif self.backend == "gemini":
            response = self._call_gemini(text, core)
        elif self.backend == "ollama":
            response = self._call_ollama(text)
        else:
            response = "⚠ Unknown AI backend configured"

        # Check for our strict ignore rule
        if response and (
            "IGNORE_THIS_CHUNK" in response
            or "SKIP" == response.strip()
            or response.strip() == "..."
            or not response.strip()
        ):
            logger.debug("AI chose to ignore this chunk (no actionable content).")
            return None

        # Dedup: skip if AI gave essentially the same response
        resp_clean = response.strip().lower()[:120]
        if resp_clean == self._last_response_text:
            logger.debug("Skipping duplicate AI response.")
            return None
        self._last_response_text = resp_clean

        # Store context
        self._context.append({
            "input": text,
            "response": response,
            "timestamp": time.time(),
        })
        logger.info(f"AI response: '{response[:80]}...'" if len(response) > 80 else f"AI response: '{response}'")

        return {
            "input": text,
            "response": response,
            "core_question": core,
            "intent": intent,
            "timestamp": time.time(),
        }

    def start_processing(self, transcript_queue):
        """Start processing transcripts from a queue."""
        self.running = True

        def _worker():
            while self.running:
                try:
                    transcript = transcript_queue.get(timeout=1.0)
                    text = transcript.get("text", "")
                    result = self.analyze(text)
                    if result:
                        self.response_queue.put(result)
                except queue.Empty:
                    continue
                except Exception as e:
                    logger.error(f"AI analysis error: {e}")

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop processing."""
        self.running = False
        if self._thread:
            self._thread.join(timeout=3)

    def get_response(self, timeout=None):
        """Get the next AI response."""
        try:
            return self.response_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def clear_context(self):
        """Clear conversation context."""
        self._context.clear()
