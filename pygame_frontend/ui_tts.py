"""Background Piper TTS player for Sméagol commentary."""

import queue
import subprocess
import threading


class TTSPlayer:
    """Speaks queued text lines via piper → aplay, serially in a background thread."""

    def __init__(self):
        self._queue = queue.Queue(maxsize=2)
        self._prefs = None
        self._lock = threading.Lock()
        self._cur_procs = []
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def update_prefs(self, prefs):
        with self._lock:
            self._prefs = prefs

    def enqueue(self, text):
        """Add text to the queue; no-op if TTS is disabled or model path unset."""
        with self._lock:
            prefs = self._prefs
        if prefs and prefs.tts_enabled and prefs.tts_model_path.strip():
            try:
                self._queue.put_nowait(text)
            except queue.Full:
                pass

    def reset(self):
        """Drain the queue and kill any in-progress speech (e.g. on new game)."""
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        with self._lock:
            procs = list(self._cur_procs)
        for p in procs:
            try:
                p.kill()
            except Exception:
                pass

    # ------------------------------------------------------------------ internals

    def _run(self):
        while True:
            text = self._queue.get()
            with self._lock:
                prefs = self._prefs
            if not prefs or not prefs.tts_enabled:
                continue
            model = prefs.tts_model_path.strip()
            if not model:
                continue
            try:
                self._speak(text, model)
            except Exception:
                pass

    def _speak(self, text, model_path):
        piper = subprocess.Popen(
            ["nice", "-n", "10", "piper", "--model", model_path, "--output-raw"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        aplay = subprocess.Popen(
            ["aplay", "--rate=16000", "--format=S16_LE", "--channels=1"],
            stdin=piper.stdout,
            stderr=subprocess.DEVNULL,
        )
        with self._lock:
            self._cur_procs = [piper, aplay]
        try:
            piper.stdout.close()
            piper.stdin.write(text.encode("utf-8", errors="replace"))
            piper.stdin.close()
            piper.wait(timeout=15)
            aplay.wait(timeout=30)
        finally:
            with self._lock:
                self._cur_procs = []
            for p in (piper, aplay):
                try:
                    p.kill()
                except Exception:
                    pass
