"""Small original UI sound effects for the native desktop app.

The short tones are synthesized locally on first use; no external audio assets
or network access are required. Audio failure is deliberately non-fatal.
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from PySide6.QtCore import QUrl, QStandardPaths
from PySide6.QtMultimedia import QSoundEffect


class UiSounds:
    """Reusable, lightweight click/confirm/navigation sound effects."""

    def __init__(self) -> None:
        self._effects: dict[str, QSoundEffect] = {}
        try:
            base = Path(QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.AppLocalDataLocation
            )) / "ui_sounds"
            base.mkdir(parents=True, exist_ok=True)
            specs = {
                "click": ([(660, 0.045), (880, 0.035)], 0.11),
                "confirm": ([(523, 0.07), (659, 0.07), (784, 0.12)], 0.16),
                "navigate": ([(740, 0.055)], 0.09),
            }
            for name, (notes, volume) in specs.items():
                path = base / f"{name}.wav"
                if not path.exists():
                    self._write_tone(path, notes)
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(str(path)))
                effect.setVolume(volume)
                self._effects[name] = effect
        except Exception:
            self._effects.clear()

    @staticmethod
    def _write_tone(path: Path, notes: list[tuple[int, float]]) -> None:
        rate = 22050
        samples: list[int] = []
        for frequency, duration in notes:
            count = int(rate * duration)
            for index in range(count):
                t = index / rate
                fade = min(1.0, index / 180, (count - index) / 450)
                value = math.sin(2 * math.pi * frequency * t) * fade * 0.23
                samples.append(int(value * 32767))
        with wave.open(str(path), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(rate)
            output.writeframes(b"".join(struct.pack("<h", value) for value in samples))

    def play(self, name: str = "click") -> None:
        effect = self._effects.get(name)
        if effect is not None:
            effect.stop()
            effect.play()
