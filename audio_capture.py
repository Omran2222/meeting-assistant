"""
PhantomEar — Desktop Audio Capture Module
Smart audio capture with PipeWire/PulseAudio — auto-detects monitor sources,
microphones, and application streams. Full logging for diagnostics.
"""
import threading
import queue
import logging
import numpy as np
import sounddevice as sd
import subprocess
import time
import os

# ──────── Logger setup ────────
LOG_DIR = os.path.expanduser("~/.local/share/phantomear/logs")
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger("audio_capture")
logger.setLevel(logging.DEBUG)

# File handler — detailed debug log
_fh = logging.FileHandler(os.path.join(LOG_DIR, "audio.log"), mode="w", encoding="utf-8")
_fh.setLevel(logging.DEBUG)
_fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
logger.addHandler(_fh)

# Console handler — warnings+
_ch = logging.StreamHandler()
_ch.setLevel(logging.INFO)
_ch.setFormatter(logging.Formatter("[AUDIO] %(message)s"))
logger.addHandler(_ch)


def _run_cmd(cmd, timeout=5):
    """Run a shell command and return stdout, or empty string on failure."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip()
    except Exception as e:
        logger.debug(f"Command failed: {' '.join(cmd)} → {e}")
        return ""


class AudioCapture:
    def __init__(self, source="auto", chunk_duration=5, samplerate=16000):
        self.samplerate = samplerate
        self.chunk_duration = chunk_duration
        self.audio_queue = queue.Queue()
        self.running = False
        self._stream = None
        self._source_pref = source
        self._buffer = np.array([], dtype=np.float32)
        self._lock = threading.Lock()
        self._chunk_count = 0
        self._silent_count = 0
        self._native_rate = None  # Device's native sample rate

        logger.info(f"AudioCapture init: source_pref={source}, chunk={chunk_duration}s, target_rate={samplerate}")

    # ──────── Discovery ────────

    def _get_pw_sources(self):
        """Get all PipeWire/PulseAudio sources with details."""
        sources = []
        output = _run_cmd(["pactl", "list", "short", "sources"])
        if not output:
            logger.warning("pactl returned empty — PulseAudio/PipeWire may not be running")
            return sources
        for line in output.split("\n"):
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) >= 2:
                src = {
                    "id": parts[0].strip(),
                    "name": parts[1].strip(),
                    "is_monitor": ".monitor" in parts[1],
                    "state": parts[-1].strip() if len(parts) >= 5 else "UNKNOWN",
                }
                sources.append(src)
                logger.debug(f"  PW source: [{src['id']}] {src['name']}  monitor={src['is_monitor']}  state={src['state']}")
        return sources

    def _get_pw_sinks(self):
        """Get all PipeWire/PulseAudio sinks."""
        sinks = []
        output = _run_cmd(["pactl", "list", "short", "sinks"])
        for line in output.split("\n"):
            if not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) >= 2:
                sinks.append({"id": parts[0].strip(), "name": parts[1].strip()})
        return sinks

    def _get_sd_devices(self):
        """Get all sounddevice devices with input channels."""
        devices = []
        try:
            all_devs = sd.query_devices()
            for i, d in enumerate(all_devs):
                if d["max_input_channels"] > 0:
                    devices.append({
                        "index": i,
                        "name": d["name"],
                        "channels": d["max_input_channels"],
                        "rate": d["default_samplerate"],
                    })
                    logger.debug(f"  SD input [{i}]: ch={d['max_input_channels']} rate={d['default_samplerate']} name={d['name']}")
        except Exception as e:
            logger.error(f"Failed to query sounddevice devices: {e}")
        return devices

    def list_sources(self):
        """List all available audio sources for the user."""
        logger.info("=== Listing all audio sources ===")
        pw_sources = self._get_pw_sources()
        sd_devices = self._get_sd_devices()
        return pw_sources

    # ──────── Smart source selection ────────

    def _set_pw_default_source(self, source_name):
        """Set the PipeWire/PulseAudio default source."""
        result = _run_cmd(["pactl", "set-default-source", source_name])
        verify = _run_cmd(["pactl", "get-default-source"])
        if source_name in verify:
            logger.info(f"✓ Default source set to: {source_name}")
            return True
        else:
            logger.warning(f"✗ Failed to set default source. Current: {verify}")
            return False

    def _find_best_source(self):
        """
        Smart source selection:
        1. Find the monitor source (captures all desktop audio including meetings)
        2. If monitor is RUNNING, use it
        3. Fallback to microphone input
        4. Last resort: use default device
        """
        logger.info("=== Auto-detecting best audio source ===")
        pw_sources = self._get_pw_sources()
        sd_devices = self._get_sd_devices()

        # Strategy 1: PipeWire monitor source (captures ALL desktop audio)
        monitors = [s for s in pw_sources if s["is_monitor"]]
        if monitors:
            # Prefer RUNNING monitor, but IDLE/SUSPENDED monitors still work
            running = [m for m in monitors if m["state"] == "RUNNING"]
            best_monitor = running[0] if running else monitors[0]
            logger.info(f"Found monitor source: {best_monitor['name']} (state={best_monitor['state']})")
            if best_monitor["state"] != "RUNNING":
                logger.info("Monitor is IDLE/SUSPENDED — this is normal when no audio is playing, it will activate automatically")

            # Set it as default so sounddevice can see it
            self._set_pw_default_source(best_monitor["name"])

            # Now try to find a matching sounddevice device
            sd.default.reset()
            sd_devices_fresh = self._get_sd_devices()

            # Try matching by name fragments
            for sd_dev in sd_devices_fresh:
                sd_name_lower = sd_dev["name"].lower()
                # Monitor sources often show up as the analog stereo device
                if "monitor" in sd_name_lower or "analog stereo" in sd_name_lower:
                    logger.info(f"✓ Matched SD device [{sd_dev['index']}]: {sd_dev['name']}")
                    return sd_dev["index"]

            # If no name match, try using default (we just set the default source)
            logger.info("No direct name match — using default device (monitor set as default)")
            return None  # None = use default

        # Strategy 2: Hardware microphone
        mic_sources = [s for s in pw_sources if not s["is_monitor"]]
        if mic_sources:
            best_mic = mic_sources[0]
            logger.info(f"No monitor found. Using microphone: {best_mic['name']}")
            self._set_pw_default_source(best_mic["name"])
            return None

        # Strategy 3: Any sounddevice input
        if sd_devices:
            logger.info(f"PipeWire sources unavailable. Using SD device [{sd_devices[0]['index']}]: {sd_devices[0]['name']}")
            return sd_devices[0]["index"]

        logger.error("No audio input devices found at all!")
        return None

    # ──────── Audio callback ────────

    @staticmethod
    def _resample(audio, orig_rate, target_rate):
        """Simple linear interpolation resampling."""
        if orig_rate == target_rate:
            return audio
        ratio = target_rate / orig_rate
        n_samples = int(len(audio) * ratio)
        indices = np.linspace(0, len(audio) - 1, n_samples)
        return np.interp(indices, np.arange(len(audio)), audio).astype(np.float32)

    def _audio_callback(self, indata, frames, time_info, status):
        """Callback for sounddevice stream — buffers audio into chunks."""
        if status:
            logger.debug(f"Stream status: {status}")

        audio_chunk = indata[:, 0].copy().astype(np.float32)

        # Resample from native rate to target rate (16kHz for Whisper)
        if self._native_rate and self._native_rate != self.samplerate:
            audio_chunk = self._resample(audio_chunk, self._native_rate, self.samplerate)

        peak = np.max(np.abs(audio_chunk))

        with self._lock:
            self._buffer = np.concatenate([self._buffer, audio_chunk])
            samples_needed = int(self.samplerate * self.chunk_duration)

            if len(self._buffer) >= samples_needed:
                chunk = self._buffer[:samples_needed]
                self._buffer = self._buffer[samples_needed:]
                chunk_peak = float(np.max(np.abs(chunk)))
                chunk_rms = float(np.sqrt(np.mean(chunk ** 2)))
                self._chunk_count += 1

                if chunk_peak < 0.01:
                    self._silent_count += 1
                    if self._silent_count % 10 == 1:
                        logger.debug(f"Silent chunk #{self._silent_count} (peak={chunk_peak:.6f})")
                else:
                    self._silent_count = 0
                    logger.debug(f"Chunk #{self._chunk_count}: peak={chunk_peak:.4f} rms={chunk_rms:.4f} — queuing for transcription")

                self.audio_queue.put(chunk)

    # ──────── Start / Stop ────────

    def start(self):
        """Start capturing audio with smart source detection."""
        if self.running:
            return

        logger.info("=" * 50)
        logger.info("Starting audio capture...")
        logger.info(f"Source preference: {self._source_pref}")

        # Determine best device
        device = None
        if self._source_pref in ("auto", "monitor"):
            device = self._find_best_source()
        else:
            # User specified a specific source name
            logger.info(f"User specified source: {self._source_pref}")
            self._set_pw_default_source(self._source_pref)
            device = None

        # Log what we're about to do
        if device is not None:
            dev_info = sd.query_devices(device)
            logger.info(f"Opening stream on device [{device}]: {dev_info['name']}")
        else:
            logger.info("Opening stream on system default input device")
            # Verify there's a usable default
            default_src = _run_cmd(["pactl", "get-default-source"])
            logger.info(f"PipeWire default source: {default_src}")

        # Try opening the stream with multiple strategies
        strategies = []
        if device is not None:
            strategies.append(("specific device", device))
        strategies.append(("system default", None))

        # Also collect fallback device indices
        sd_devs = self._get_sd_devices()
        for sd_dev in sd_devs:
            if sd_dev["index"] != device:
                strategies.append((f"fallback: {sd_dev['name']}", sd_dev["index"]))

        last_error = None
        for strategy_name, dev in strategies:
            try:
                logger.info(f"Trying strategy: {strategy_name} (device={dev})")

                # Get the device's native sample rate
                if dev is not None:
                    dev_info = sd.query_devices(dev)
                    native_rate = int(dev_info["default_samplerate"])
                else:
                    # For default device, try common rates
                    native_rate = 48000

                self._native_rate = native_rate
                logger.info(f"  Native rate: {native_rate}Hz → will resample to {self.samplerate}Hz")

                self._stream = sd.InputStream(
                    samplerate=native_rate,
                    channels=1,
                    dtype="float32",
                    device=dev,
                    callback=self._audio_callback,
                    blocksize=int(native_rate * 0.5),
                )
                self._stream.start()
                self.running = True

                # Verify the stream is actually getting data
                actual_dev = self._stream.device
                logger.info(f"✓ Stream started successfully! device={actual_dev}")
                logger.info(f"  samplerate={self._stream.samplerate}, channels={self._stream.channels}")
                logger.info(f"  blocksize={self._stream.blocksize}, latency={self._stream.latency}")
                return

            except Exception as e:
                last_error = e
                logger.warning(f"✗ Strategy '{strategy_name}' failed: {e}")
                if self._stream:
                    try:
                        self._stream.close()
                    except Exception:
                        pass
                    self._stream = None
                continue

        self.running = False
        logger.error(f"All audio capture strategies failed! Last error: {last_error}")
        raise RuntimeError(f"Failed to start audio capture after trying all strategies: {last_error}")

    def stop(self):
        """Stop capturing audio."""
        logger.info(f"Stopping audio capture. Total chunks: {self._chunk_count}, silent: {self._silent_count}")
        self.running = False
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
                logger.info("Stream closed cleanly")
            except Exception as e:
                logger.warning(f"Error closing stream: {e}")
            self._stream = None

    def get_chunk(self, timeout=None):
        """Get the next audio chunk from the queue."""
        try:
            return self.audio_queue.get(timeout=timeout)
        except queue.Empty:
            return None
