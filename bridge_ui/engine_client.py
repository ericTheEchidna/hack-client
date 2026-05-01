"""Subprocess wrapper for the NetHack bridge engine."""

import logging
import os
import queue
import subprocess
import sys

from .protocol import parse_engine_line, EngineHello

_log = logging.getLogger(__name__)

_LEGACY_HELLO = EngineHello(version=0, caps=frozenset())


class Engine:
    """Launch and communicate with any process that speaks hack2bridge."""

    def __init__(self, binary, args=(), env=None):
        self._binary = binary
        self._args = tuple(args)
        self._env_overrides = dict(env) if env else None
        self._proc = None
        self._stdout_buffer = b""
        self.q = queue.Queue()  # (raw_line, parsed)
        self._saw_hello = False

    def start(self):
        if self._env_overrides:
            env = os.environ.copy()
            env.update(self._env_overrides)
        else:
            env = None  # inherit parent environment unchanged

        self._proc = subprocess.Popen(
            [self._binary, *self._args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=sys.stderr,
            bufsize=0,
            env=env,
        )
        if self._proc.stdout is not None:
            os.set_blocking(self._proc.stdout.fileno(), False)
        self._stdout_buffer = b""

    def restart(self):
        self.stop()
        self.start()

    def stop(self):
        if self._proc:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=2)
            except (subprocess.TimeoutExpired, OSError):
                try:
                    self._proc.kill()
                except OSError:
                    pass
            self._proc = None
        self._stdout_buffer = b""
        self._saw_hello = False

        while not self.q.empty():
            try:
                self.q.get_nowait()
            except queue.Empty:
                break

    @property
    def is_running(self):
        return self._proc is not None and self._proc.poll() is None

    def send(self, text):
        if self._proc and self._proc.stdin:
            try:
                self._proc.stdin.write(text.encode())
                self._proc.stdin.flush()
            except (BrokenPipeError, OSError):
                pass

    def pump_output(self):
        """Drain any available engine stdout without blocking the UI thread."""
        if not self._proc or not self._proc.stdout:
            return

        try:
            while True:
                try:
                    chunk = os.read(self._proc.stdout.fileno(), 4096)
                except BlockingIOError:
                    break

                if not chunk:
                    break

                self._stdout_buffer += chunk
                while b"\n" in self._stdout_buffer:
                    raw_line, self._stdout_buffer = self._stdout_buffer.split(b"\n", 1)
                    line = raw_line.decode("utf-8", errors="replace")
                    ev = parse_engine_line(line)
                    if isinstance(ev, EngineHello):
                        self._saw_hello = True
                    elif not self._saw_hello:
                        _log.warning("no engine.hello before first event; assuming legacy bridge")
                        self.q.put(("", _LEGACY_HELLO))
                        self._saw_hello = True
                    self.q.put((line, ev))
        except (ValueError, OSError):
            return
