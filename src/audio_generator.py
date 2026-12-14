from __future__ import annotations

import asyncio
import math
import shutil
import struct
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import requests

from src.config import GENRE_CONFIG, Settings, get_ffmpeg_binary
from src.story_generator import EpisodeScript


@dataclass
class WordTiming:
    word: str
    start: float
    end: float


@dataclass
class SceneAudio:
    scene_number: int
    audio_path: Path
    duration: float
    words: List[WordTiming]


@dataclass
class EpisodeAudio:
    full_voice_path: Path
    total_duration: float
    scene_audios: List[SceneAudio]
    all_words: List[WordTiming]


def _probe_wav_duration(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate)


def _estimate_word_timings(text: str, duration: float) -> List[WordTiming]:
    words = [w for w in text.strip().split() if w]
    if not words or duration <= 0:
        return []
    weights = [max(2, len(w)) for w in words]
    total_w = sum(weights)
    cursor = 0.0
    timings: List[WordTiming] = []
    for w, wt in zip(words, weights):
        seg = duration * (wt / float(total_w))
        timings.append(WordTiming(word=w, start=cursor, end=cursor + seg))
        cursor += seg
    return timings


async def _edge_tts_scene(
    text: str, voice: str, rate: str, mp3_path: Path
) -> List[WordTiming]:
    import edge_tts

    communicate = edge_tts.Communicate(
        text=text, voice=voice, rate=rate, boundary="WordBoundary"
    )
    words: List[WordTiming] = []
    with open(mp3_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start_s = chunk["offset"] / 10_000_000.0
                dur_s = chunk["duration"] / 10_000_000.0
                words.append(WordTiming(word=chunk["text"], start=start_s, end=start_s + dur_s))
    return words


def _convert_to_wav(src: Path, dst_wav: Path, ffmpeg_bin: str, trim_silence: bool = True) -> None:
    cmd = [ffmpeg_bin, "-y", "-i", str(src)]
    if trim_silence:
        # Elimina silencios muertos al inicio/final para ritmo fluido tipo Shorts Accelerator
        cmd.extend([
            "-af",
            "silenceremove=start_periods=1:start_silence=0.03:start_threshold=-42dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.03:start_threshold=-42dB,areverse",
        ])
    cmd.extend(["-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(dst_wav)])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _elevenlabs_tts_scene(text: str, mp3_path: Path, settings: Settings) -> bool:
    if not settings.elevenlabs_api_key:
        raise RuntimeError("Falta ELEVENLABS_API_KEY en .env")
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{settings.elevenlabs_voice_id}"
    headers = {
        "xi-api-key": settings.elevenlabs_api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.45, "similarity_boost": 0.78, "style": 0.35},
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=45)
    if resp.status_code == 200 and len(resp.content) > 1000:
        mp3_path.write_bytes(resp.content)
        return True
    return False


def _macos_say_fallback(text: str, wav_path: Path, ffmpeg_bin: str) -> bool:
    say_bin = shutil.which("say")
    if not say_bin:
        return False
    aiff_path = wav_path.with_suffix(".aiff")
    # Intentar voz en español de macOS si existe, si no la voz por defecto
    for voice_args in (["-v", "Paulina", "-r", "190"], ["-v", "Monica", "-r", "190"], ["-r", "190"]):
        res = subprocess.run(
            [say_bin, *voice_args, "-o", str(aiff_path), text],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if res.returncode == 0 and aiff_path.exists() and aiff_path.stat().st_size > 2000:
            _convert_to_wav(aiff_path, wav_path, ffmpeg_bin)
            aiff_path.unlink(missing_ok=True)
            if _probe_wav_duration(wav_path) > 0.3:
                return True
        aiff_path.unlink(missing_ok=True)
    return False


def _synthetic_speech_placeholder(text: str, wav_path: Path) -> None:
    """Último respaldo 100% offline si no hay internet ni comando 'say'."""
    word_count = max(4, len(text.split()))
    duration = max(3.0, word_count * 0.36)
    sr = 44100
    total_frames = int(duration * sr)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(total_frames):
            t = i / float(sr)
            env = 0.04 * (0.5 + 0.5 * math.sin(2 * math.pi * 3.5 * t))
            sample = int(32767 * env * math.sin(2 * math.pi * 220.0 * t))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))


def _concat_wavs(wav_paths: List[Path], out_wav: Path, pause_sec: float = 0.18) -> List[Tuple[float, float]]:
    """Une los WAV de escenas añadiendo una micro-pausa natural entre escenas."""
    sr = 44100
    pause_samples = int(sr * pause_sec)
    silence_bytes = b"\x00\x00" * pause_samples

    offsets: List[Tuple[float, float]] = []
    cursor = 0.0
    with wave.open(str(out_wav), "wb") as out_wf:
        out_wf.setnchannels(1)
        out_wf.setsampwidth(2)
        out_wf.setframerate(sr)
        for idx, p in enumerate(wav_paths):
            with wave.open(str(p), "rb") as in_wf:
                raw = in_wf.readframes(in_wf.getnframes())
                dur = in_wf.getnframes() / float(in_wf.getframerate())
            out_wf.writeframes(raw)
            actual_pause = pause_sec if idx < len(wav_paths) - 1 else 0.25
            if actual_pause > 0:
                out_wf.writeframes(b"\x00\x00" * int(sr * actual_pause))
            scene_total = dur + actual_pause
            offsets.append((cursor, scene_total))
            cursor += scene_total
    return offsets


def generate_episode_audio(
    genre: str,
    episode: EpisodeScript,
    work_dir: Path,
    settings: Settings,
    voice_override: Optional[str] = None,
) -> EpisodeAudio:
    """Genera la narración por escena con ritmo ágil (sin silencios muertos) y timestamps."""
    audio_dir = work_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = get_ffmpeg_binary()

    voice = voice_override or GENRE_CONFIG[genre]["voice"]
    rate = GENRE_CONFIG[genre]["voice_rate"]

    scene_wavs: List[Path] = []
    raw_scene_words: List[List[WordTiming]] = []

    for scene in episode.scenes:
        mp3_path = audio_dir / f"scene_{scene.scene_number:02d}.mp3"
        wav_path = audio_dir / f"scene_{scene.scene_number:02d}.wav"
        words: List[WordTiming] = []
        ok = False

        if settings.tts_provider == "elevenlabs":
            if _elevenlabs_tts_scene(scene.narration, mp3_path, settings):
                _convert_to_wav(mp3_path, wav_path, ffmpeg_bin, trim_silence=True)
                ok = True
            if not ok:
                raise RuntimeError(f"Falló ElevenLabs en la escena {scene.scene_number}.")
        elif settings.tts_provider == "edge_tts":
            last_err = None
            for _ in range(3):
                try:
                    words = asyncio.run(_edge_tts_scene(scene.narration, voice, rate, mp3_path))
                    if mp3_path.exists() and mp3_path.stat().st_size > 1000:
                        _convert_to_wav(mp3_path, wav_path, ffmpeg_bin, trim_silence=True)
                        ok = True
                        break
                except Exception as exc:
                    last_err = exc
            if not ok:
                raise RuntimeError(
                    f"Falló Edge-TTS en la escena {scene.scene_number}: {last_err}. "
                    "Verifica tu conexión a internet."
                )
        else:
            ok = _macos_say_fallback(scene.narration, wav_path, ffmpeg_bin)
            if not ok:
                _synthetic_speech_placeholder(scene.narration, wav_path)

        dur = _probe_wav_duration(wav_path)
        # Re-escalar timestamps si el recorte de silencio acortó el clip para mantener sincronía exacta
        if words and words[-1].end > 0:
            scale = dur / words[-1].end
            if abs(scale - 1.0) > 0.03:
                words = [
                    WordTiming(word=w.word, start=w.start * scale, end=w.end * scale)
                    for w in words
                ]
        if not words:
            words = _estimate_word_timings(scene.narration, dur)

        scene_wavs.append(wav_path)
        raw_scene_words.append(words)

    full_voice_path = audio_dir / "voice_full.wav"
    offsets = _concat_wavs(scene_wavs, full_voice_path, pause_sec=0.06)

    scene_audios: List[SceneAudio] = []
    all_words: List[WordTiming] = []
    total_duration = 0.0

    for scene, wav_path, words, (start_offset, scene_total_dur) in zip(
        episode.scenes, scene_wavs, raw_scene_words, offsets
    ):
        shifted = [
            WordTiming(word=w.word, start=w.start + start_offset, end=w.end + start_offset)
            for w in words
        ]
        scene_audios.append(
            SceneAudio(
                scene_number=scene.scene_number,
                audio_path=wav_path,
                duration=scene_total_dur,
                words=shifted,
            )
        )
        all_words.extend(shifted)
        total_duration = start_offset + scene_total_dur

    return EpisodeAudio(
        full_voice_path=full_voice_path,
        total_duration=total_duration,
        scene_audios=scene_audios,
        all_words=all_words,
    )
