"""Gera os temas de som dos lembretes (data/sounds/*.ogg) por síntese.

Os sons são originais (gerados aqui), sem licença de terceiros.
Uso: python3 scripts/make_sounds.py
"""

from __future__ import annotations

import math
import subprocess
import struct
import wave
from pathlib import Path

RATE = 22050
OUT = Path(__file__).resolve().parent.parent / "data" / "sounds"


def tone(freq: float, dur: float, partials, decay: float, attack: float = 0.004, start: float = 0.0):
    """Lista de (tempo_inicial, amostras) de uma nota com parciais [(razão, amplitude)]."""
    n = int(dur * RATE)
    out = []
    for i in range(n):
        t = i / RATE
        env = min(1.0, t / attack) * math.exp(-t / decay)
        s = sum(a * math.sin(2 * math.pi * freq * r * t) for r, a in partials)
        out.append(s * env)
    return start, out


def mix(notes, total: float):
    buf = [0.0] * int(total * RATE)
    for start, samples in notes:
        o = int(start * RATE)
        for i, s in enumerate(samples):
            if o + i < len(buf):
                buf[o + i] += s
    peak = max(abs(x) for x in buf) or 1.0
    gain = 0.5 / peak  # cerca de -6 dB
    return [x * gain for x in buf]


def save(name: str, samples) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32767)) for s in samples))


BELL = [(1.0, 1.0), (2.0, 0.6), (3.01, 0.35), (4.17, 0.25), (5.43, 0.15)]
MARIMBA = [(1.0, 1.0), (3.93, 0.35), (9.24, 0.08)]
SOFT = [(1.0, 1.0), (2.0, 0.12)]

SOUNDS = {
    # Sino: duas badaladas, a segunda uma quarta acima.
    "sino": mix([tone(880, 1.4, BELL, 0.45), tone(1174.7, 1.4, BELL, 0.5, start=0.22)], 1.7),
    # Marimba: três notas rápidas subindo (dó, mi, sol).
    "marimba": mix([tone(f, 0.5, MARIMBA, 0.12, start=i * 0.11)
                    for i, f in enumerate((1046.5, 1318.5, 1568.0))], 0.85),
    # Suave: arpejo lento com ataque macio.
    "suave": mix([tone(f, 1.3, SOFT, 0.5, attack=0.06, start=i * 0.18)
                  for i, f in enumerate((659.3, 830.6, 987.8))], 1.8),
}

def to_ogg(name: str) -> None:
    """WAV → OGG Vorbis (abre com os plugins básicos do GStreamer, inclusive no Snap)."""
    wav, ogg = OUT / f"{name}.wav", OUT / f"{name}.ogg"
    subprocess.run(["gst-launch-1.0", "-q", "filesrc", f"location={wav}", "!", "wavparse", "!",
                    "audioconvert", "!", "vorbisenc", "quality=0.6", "!", "oggmux", "!",
                    "filesink", f"location={ogg}"], check=True)
    wav.unlink()


if __name__ == "__main__":
    for name, samples in SOUNDS.items():
        save(name, samples)
        to_ogg(name)
        print(f"{name}.ogg: {len(samples) / RATE:.1f}s")
