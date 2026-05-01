"""Sméagol — snarky AI game commentator powered by Claude or Ollama."""

import os
import threading

_CLAUDE_DEFAULT_MODEL = "claude-haiku-4-5-20251001"
_OLLAMA_DEFAULT_MODEL = "llama3"


_MAX_COMMENT_CHARS = 100

_SYSTEM_PROMPT = f"""\
You are a sardonic dungeon spirit commenting on a NetHack run. You speak\
 mostly in plain English but occasionally slip into Gollum-ish muttering\
 when excited or disturbed. You're dry, darkly funny, sometimes helpful,\
 sometimes ominous. You have a particular fixation on gold and the Amulet\
 of Yendor. Keep every comment to one short sentence, strictly under\
 {_MAX_COMMENT_CHARS} characters. No quotation marks. Vary your tone."""

# Minimum turns between periodic (non-event) comments
_COMMENT_INTERVAL = 25

# Extra prompt snippets injected for specific events
_EVENT_PROMPTS = {
    "level_up":   "The player just gained an experience level! React with envy and/or begrudging respect.",
    "near_death": "The player is nearly dead (under 25% HP)! React with gleeful anticipation or panicked concern.",
    "death":      "The player just DIED. Gloat, mourn, or both.",
    "amulet":     "The player found or touched the Amulet of Yendor — THE PRECIOUS! React with intense longing and fury.",
    "descend":    "The player descended deeper into the dungeon. React to the darkness and danger ahead.",
    "item":       "The player just picked up or used something interesting. Comment on whether we wants it.",
    "combat":     "Intense combat is happening. React with bloodthirst or horror.",
}


class Commentator:
    """Background-thread AI commentator with event-based triggers.

    Call ``maybe_comment()`` after game turns for periodic comments.
    Call ``trigger_event(event)`` for immediate event-driven comments.
    Read ``.comment`` to display the latest text.
    """

    def __init__(self, prefs=None):
        self._comment = "Yesss, precious... a new adventurer enters the nassty dungeon. Gollum, gollum."
        self._pending = False
        self._client = None
        self._prefs = prefs
        self._lock = threading.Lock()
        self._last_trigger_turn = -_COMMENT_INTERVAL
        self._history = []        # list of (turn, text) pairs
        self._history_count = 0   # monotonic, for change detection
        self._tts = None

    def update_prefs(self, prefs):
        with self._lock:
            self._prefs = prefs
            self._client = None  # reset so client is recreated with new settings

    def set_tts(self, player):
        self._tts = player

    # ------------------------------------------------------------------ API

    @property
    def comment(self):
        with self._lock:
            return self._comment

    @property
    def is_pending(self):
        with self._lock:
            return self._pending

    @property
    def history(self):
        with self._lock:
            return list(self._history)

    @property
    def history_count(self):
        with self._lock:
            return self._history_count

    def maybe_comment(self, stats, msg_log, turn):
        """Trigger a periodic comment if the turn interval has elapsed."""
        with self._lock:
            if self._pending:
                return
            if turn - self._last_trigger_turn < _COMMENT_INTERVAL:
                return
            self._last_trigger_turn = turn
            self._pending = True

        recent = msg_log.visible_lines(10)
        thread = threading.Thread(
            target=self._fetch,
            args=(stats, [e.text for e in recent], turn, None),
            daemon=True,
        )
        thread.start()

    def trigger_event(self, event_name, stats, msg_log, turn):
        """Immediately fire a comment for a notable game event."""
        with self._lock:
            if self._pending:
                return
            self._last_trigger_turn = turn  # reset interval too
            self._pending = True

        recent = msg_log.visible_lines(6)
        thread = threading.Thread(
            target=self._fetch,
            args=(stats, [e.text for e in recent], turn, event_name),
            daemon=True,
        )
        thread.start()

    def reset(self):
        with self._lock:
            self._comment = "Yesss, a new game... we watches, precious. Gollum."
            self._pending = False
            self._last_trigger_turn = -_COMMENT_INTERVAL
            self._history = []
            self._history_count = 0

    # ------------------------------------------------------------------ internals

    def _backend(self):
        return (self._prefs.ai_backend if self._prefs else "claude")

    def _model(self):
        m = self._prefs.ai_model.strip() if self._prefs else ""
        if m:
            return m
        return _OLLAMA_DEFAULT_MODEL if self._backend() == "ollama" else _CLAUDE_DEFAULT_MODEL

    def _ensure_client(self):
        if self._client is not None:
            return True
        backend = self._backend()
        if backend == "disabled":
            return False
        if backend == "ollama":
            try:
                import urllib.request  # stdlib — always available
                self._client = "ollama"
                return True
            except Exception:
                return False
        # claude
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            return False
        try:
            import anthropic
            self._client = anthropic.Anthropic(api_key=key)
            return True
        except ImportError:
            return False

    def _fetch(self, stats, messages, turn, event_name):
        try:
            if not self._ensure_client():
                return

            msg_text = "\n".join(messages) if messages else "(silence in the dark)"
            context = (
                f"Turn {turn}. {stats.name or 'Unknown'} the {stats.title or '?'}, "
                f"HP {stats.hp}/{stats.hpmax}, AC {stats.ac}, "
                f"Dlvl {stats.dlvl}, XL {stats.xp}. "
                f"Recent messages:\n{msg_text}"
            )
            with self._lock:
                recent = list(self._history[-3:])
            if recent:
                prior = "\n".join(f"- {txt}" for _, txt in recent)
                context += f"\n\nYour last comments (do not repeat these topics or phrasings):\n{prior}"
            if event_name and event_name in _EVENT_PROMPTS:
                context += f"\n\n[CONTEXT: {_EVENT_PROMPTS[event_name]}]"
            context += f"\n\nRespond with exactly one sentence, under {_MAX_COMMENT_CHARS} characters."

            if self._backend() == "ollama":
                text = self._fetch_ollama(context)
            else:
                text = self._fetch_claude(context)

            with self._lock:
                self._comment = text
                self._history.append((turn, text))
                self._history_count += 1
                tts = self._tts
            if tts:
                tts.enqueue(text)
        except Exception as exc:
            with self._lock:
                self._comment = f"(Sméagol is confused: {exc!s:.60})"
                self._history.append((turn, self._comment))
                self._history_count += 1
                tts = self._tts
            if tts:
                tts.enqueue(self._comment)
        finally:
            with self._lock:
                self._pending = False

    def _fetch_claude(self, context):
        import anthropic
        resp = self._client.messages.create(
            model=self._model(),
            max_tokens=80,
            system=[
                {
                    "type": "text",
                    "text": _SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": context}],
        )
        return resp.content[0].text.strip().split("\n")[0][:_MAX_COMMENT_CHARS]

    def _fetch_ollama(self, context):
        import json
        import urllib.request
        url = (self._prefs.ai_ollama_url if self._prefs else "http://localhost:11434")
        url = url.rstrip("/") + "/api/chat"
        payload = json.dumps({
            "model": self._model(),
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": context},
            ],
            "stream": False,
            "options": {"num_predict": 80},
        }).encode()
        req = urllib.request.Request(url, data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
        return data["message"]["content"].strip().split("\n")[0][:_MAX_COMMENT_CHARS]
