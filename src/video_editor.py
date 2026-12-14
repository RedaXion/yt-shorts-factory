from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List, Tuple

from src.audio_generator import EpisodeAudio, WordTiming
from src.config import CAPTION_STYLES, GENRE_CONFIG, VIDEO_FPS, VIDEO_HEIGHT, VIDEO_WIDTH, get_ffmpeg_binary
from src.sfx_generator import generate_ambient_music, generate_sfx_track
from src.story_generator import EpisodeScript


def _format_ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    centis = int(round((seconds - int(seconds)) * 100))
    if centis >= 100:
        secs += 1
        centis = 0
    return f"{hrs}:{mins:02d}:{secs:02d}.{centis:02d}"


def _escape_ass(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def build_kinetic_subtitles(
    words: List[WordTiming], genre: str, out_ass: Path, caption_style: str = "karaoke_gold"
) -> Path:
    """Crea subtítulos virales estilo Viblo/Karaoke con animación pop-in en la palabra activa."""
    preset = CAPTION_STYLES.get(caption_style, CAPTION_STYLES["karaoke_gold"])
    accent = preset["accent"] if caption_style in CAPTION_STYLES else GENRE_CONFIG[genre]["subtitle_accent"]
    primary = preset["primary"]
    outline = preset["outline"]
    fontsize = preset["fontsize"]
    margin_v = preset["margin_v"]

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {VIDEO_WIDTH}
PlayResY: {VIDEO_HEIGHT}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial Black,{fontsize},{primary},&H0000FFFF,{outline},&H90000000,-1,0,0,0,100,100,0,0,1,9,4,2,80,80,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    # Bloques súper ágiles de 2 palabras (o 3 muy cortas) para lectura instantánea en Shorts
    chunks: List[List[WordTiming]] = []
    current: List[WordTiming] = []
    for w in words:
        current.append(w)
        char_len = sum(len(x.word) for x in current) + len(current) - 1
        ends_punct = w.word.endswith((".", "!", "?", ",", ":", ";"))
        if len(current) >= 2 and char_len >= 11 or len(current) >= 3 or ends_punct:
            chunks.append(current)
            current = []
    if current:
        chunks.append(current)

    events: List[str] = []
    for chunk in chunks:
        for active_idx, active_word in enumerate(chunk):
            start_t = _format_ass_time(active_word.start)
            end_t = _format_ass_time(max(active_word.end, active_word.start + 0.08))
            styled_words: List[str] = []
            for i, item in enumerate(chunk):
                clean = _escape_ass(item.word.upper())
                if i == active_idx:
                    # Animación pop-in estilo karaoke viral
                    styled_words.append(
                        f"{{\\c{accent}\\fscx100\\fscy100\\t(0,65,\\fscx116\\fscy116)\\t(65,140,\\fscx106\\fscy106)}}"
                        f"{clean}{{\\c{primary}\\fscx100\\fscy100}}"
                    )
                else:
                    styled_words.append(clean)
            line_text = " ".join(styled_words)
            events.append(f"Dialogue: 0,{start_t},{end_t},Default,,0,0,0,,{line_text}")

    out_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass


def _render_scene_clip(
    image_path: Path,
    duration: float,
    camera: str,
    out_mp4: Path,
    ffmpeg_bin: str,
) -> None:
    frames = max(1, int(round(duration * VIDEO_FPS)))

    # Expresiones dinámicas de Ken Burns 2.5D para cortes rápidos de 2-3s
    if camera == "zoom_out":
        zoom_expr = f"max(1.0,1.18-0.18*on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif camera == "pan_left":
        zoom_expr = "1.14"
        x_expr = f"(iw-iw/zoom)*(1-on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif camera == "pan_right":
        zoom_expr = "1.14"
        x_expr = f"(iw-iw/zoom)*(on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"
    else:  # zoom_in
        zoom_expr = f"min(1.18,1.0+0.18*on/{frames})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    vf = (
        f"scale=1280:2276:force_original_aspect_ratio=increase,"
        f"crop=1280:2276,"
        f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={VIDEO_FPS},"
        f"eq=contrast=1.06:saturation=1.16,"
        f"vignette=PI/7,"
        f"format=yuv420p"
    )

    cmd = [
        ffmpeg_bin,
        "-y",
        "-loop",
        "1",
        "-i",
        str(image_path),
        "-t",
        f"{duration:.3f}",
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def assemble_short_video(
    genre: str,
    episode: EpisodeScript,
    image_paths: List[Path],
    episode_audio: EpisodeAudio,
    work_dir: Path,
    final_output_path: Path,
    caption_style: str = "karaoke_gold",
) -> Path:
    """Ensambla escenas 2.5D, subtítulos cinéticos, voz, música ambiental y SFX en un MP4 9:16."""
    ffmpeg_bin = get_ffmpeg_binary()
    clips_dir = work_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    # 1. Renderizar cada escena con su duración exacta sincronizada a la voz
    clip_paths: List[Path] = []
    cue_points: List[Tuple[float, str]] = []
    cursor = 0.0

    for scene, img_path, sc_audio in zip(episode.scenes, image_paths, episode_audio.scene_audios):
        clip_path = clips_dir / f"clip_{scene.scene_number:02d}.mp4"
        _render_scene_clip(
            image_path=img_path,
            duration=sc_audio.duration,
            camera=scene.camera,
            out_mp4=clip_path,
            ffmpeg_bin=ffmpeg_bin,
        )
        clip_paths.append(clip_path)
        if cursor > 0.05:
            cue_points.append((max(0.0, cursor - 0.12), scene.sfx))
        cursor += sc_audio.duration

    # 2. Concatenar clips de video
    concat_list = work_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in clip_paths) + "\n",
        encoding="utf-8",
    )
    video_no_audio = work_dir / "video_concat.mp4"
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            str(video_no_audio),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # 3. Generar subtítulos ASS cinéticos estilo Viblo
    ass_path = build_kinetic_subtitles(
        words=episode_audio.all_words,
        genre=genre,
        out_ass=work_dir / "subtitles.ass",
        caption_style=caption_style,
    )

    # 4. Generar cama musical y pista de SFX sincronizada
    music_path = generate_ambient_music(
        genre=genre,
        duration_sec=episode_audio.total_duration,
        out_wav=work_dir / "music.wav",
    )
    sfx_path = generate_sfx_track(
        cue_points=cue_points,
        total_duration=episode_audio.total_duration,
        out_wav=work_dir / "sfx.wav",
    )

    # 5. Mezcla final: video + subtítulos + voz + música + SFX
    final_output_path.parent.mkdir(parents=True, exist_ok=True)
    filter_complex = (
        "[0:v]ass=subtitles.ass[vout];"
        "[1:a]volume=1.35,dynaudnorm=f=150:g=15[voice];"
        "[2:a]volume=0.20,afade=t=in:st=0:d=0.6[music];"
        "[3:a]volume=0.45[sfx];"
        "[voice][music][sfx]amix=inputs=3:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]"
    )

    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(video_no_audio.resolve()),
        "-i",
        str(episode_audio.full_voice_path.resolve()),
        "-stream_loop",
        "-1",
        "-i",
        str(music_path.resolve()),
        "-i",
        str(sfx_path.resolve()),
        "-filter_complex",
        filter_complex,
        "-map",
        "[vout]",
        "-map",
        "[aout]",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-shortest",
        str(final_output_path.resolve()),
    ]
    subprocess.run(
        cmd,
        cwd=str(work_dir),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return final_output_path
