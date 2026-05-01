"""Sound playback manager for Hack2.

Wraps pygame.mixer with lazy sound loading and per-file volume scaling.
The engine emits < sound.play file="..." vol=N, where file is an absolute
path (as constructed by sounds.c from SOUNDDIR + mapping filename) and vol
is 0-127.
"""

import os
import pygame

_MAX_CHANNELS = 8


class SoundManager:
    def __init__(self):
        self._enabled = False
        self._cache: dict[str, pygame.mixer.Sound | None] = {}

    def init(self):
        try:
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(_MAX_CHANNELS)
            self._enabled = True
        except Exception as exc:
            import sys
            print(f"[sound] mixer init failed: {exc}", file=sys.stderr)

    def quit(self):
        if self._enabled:
            pygame.mixer.quit()
            self._enabled = False

    def play_file(self, filepath: str, vol: int = 100):
        if not self._enabled or not filepath:
            return
        snd = self._cache.get(filepath)
        if snd is None and filepath not in self._cache:
            if os.path.exists(filepath):
                try:
                    snd = pygame.mixer.Sound(filepath)
                except Exception:
                    snd = None
            self._cache[filepath] = snd
        if snd is not None:
            snd.set_volume(max(0.0, min(1.0, vol / 127.0)))
            snd.play()


sound_manager = SoundManager()
