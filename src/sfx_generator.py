from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from src.config import MUSIC_DIR


# Acordes ambientales por género (frecuencias en Hz) — 100% libres de derechos
GENRE_CHORDS: Dict[str, List[Tuple[float, ...]]] = {
    "misterio": [
        (220.0, 261.63, 329.63),  # Am
        (174.61, 220.0, 261.63),  # F
        (196.0, 246.94, 293.66),  # G
        (164.81, 246.94, 329.63), # Em
    ],
    "suspenso": [
        (146.83, 220.0, 261.63),  # Dm7
        (130.81, 196.0, 246.94),  # Cmaj7
        (116.54, 174.61, 220.0),  # Bbmaj7
        (110.0, 164.81, 220.0),   # A5
    ],
    "humor": [
        (261.63, 329.63, 392.0),  # C
        (293.66, 349.23, 440.0),  # Dm
        (196.0, 246.94, 392.0),   # G
        (261.63, 329.63, 523.25), # C high
    ],
    "alegria": [
        (261.63, 329.63, 392.0),  # C
        (196.0, 246.94, 293.66),  # G
        (220.0, 261.63, 329.63),  # Am
        (174.61, 220.0, 261.63),  # F
    ],
    "esperanza": [
        (174.61, 220.0, 261.63, 329.63), # Fmaj7
        (196.0, 246.94, 293.66, 392.0),  # G
        (220.0, 261.63, 329.63, 392.0),  # Am7
        (261.63, 329.63, 392.0, 523.25), # C
    ],
}


def find_user_music_track(genre: str) -> Optional[Path]:
    """Si el usuario coloca pistas propias en assets/music/<genre>/, las usa automáticamente."""
    genre_dir = MUSIC_DIR / genre
    if genre_dir.exists():
        tracks = [p for p in genre_dir.iterdir() if p.suffix.lower() in (".mp3", ".wav", ".m4a")]
        if tracks:
            return random.choice(tracks)
    return None


def generate_ambient_music(genre: str, duration_sec: float, out_wav: Path) -> Path:
    """Genera una cama musical suave, cinematográfica y 100% libre de derechos."""
    custom = find_user_music_track(genre)
    if custom:
        return custom

    sr = 22050
    total_frames = int((duration_sec + 1.0) * sr)
    chords = GENRE_CHORDS.get(genre, GENRE_CHORDS["esperanza"])
    chord_dur = 4.0

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)

        buf = bytearray()
        for i in range(total_frames):
            t = i / float(sr)
            chord_idx = int(t // chord_dur) % len(chords)
            local_t = t % chord_dur
            # Envolvente suave en cada cambio de acorde para evitar clics
            fade = min(1.0, local_t / 0.35, (chord_dur - local_t) / 0.35)
            # Fade global al inicio y final
            global_fade = min(1.0, t / 0.8, max(0.0, (duration_sec - t) / 1.0))

            freqs = chords[chord_idx]
            val = 0.0
            for f in freqs:
                val += math.sin(2.0 * math.pi * f * t) * 0.28
                val += math.sin(2.0 * math.pi * (f * 0.5) * t) * 0.12

            # Pulso sutil para humor/suspenso
            pulse = 0.85 + 0.15 * math.sin(2.0 * math.pi * 1.25 * t)
            sample = val * fade * global_fade * pulse * 0.22
            sample_int = max(-32767, min(32767, int(sample * 32767)))
            buf.extend(struct.pack("<h", sample_int))

        wf.writeframes(bytes(buf))
    return out_wav


def generate_sfx_track(
    cue_points: List[Tuple[float, str]], total_duration: float, out_wav: Path
) -> Path:
    """Genera una pista WAV con micro-efectos de sonido sincronizados en los cortes de escena."""
    sr = 22050
    total_frames = int((total_duration + 0.5) * sr)
    samples = [0.0] * total_frames
    rng = random.Random(42)

    for start_s, kind in cue_points:
        start_idx = int(start_s * sr)
        if kind == "chime":
            dur = 0.45
            n = int(dur * sr)
            for k in range(n):
                if start_idx + k >= total_frames:
                    break
                t = k / float(sr)
                env = math.exp(-t * 7.0)
                s = (math.sin(2 * math.pi * 880 * t) + 0.5 * math.sin(2 * math.pi * 1320 * t)) * env * 0.25
                samples[start_idx + k] += s
        elif kind == "pop":
            dur = 0.14
            n = int(dur * sr)
            for k in range(n):
                if start_idx + k >= total_frames:
                    break
                t = k / float(sr)
                freq = 320 + 600 * (t / dur)
                env = math.exp(-t * 22.0)
                samples[start_idx + k] += math.sin(2 * math.pi * freq * t) * env * 0.30
        elif kind == "pulse":
            dur = 0.55
            n = int(dur * sr)
            for k in range(n):
                if start_idx + k >= total_frames:
                    break
                t = k / float(sr)
                env = math.sin(math.pi * t / dur)
                samples[start_idx + k] += math.sin(2 * math.pi * 95 * t) * env * 0.32
        else:  # whoosh
            dur = 0.28
            n = int(dur * sr)
            prev = 0.0
            for k in range(n):
                if start_idx + k >= total_frames:
                    break
                t = k / float(sr)
                env = math.sin(math.pi * t / dur)
                white = rng.uniform(-1.0, 1.0)
                filtered = 0.82 * prev + 0.18 * white
                prev = filtered
                samples[start_idx + k] += filtered * env * 0.24

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        buf = bytearray()
        for s in samples:
            val = max(-32767, min(32767, int(s * 32767)))
            buf.extend(struct.pack("<h", val))
        wf.writeframes(bytes(buf))
    return out_wav
