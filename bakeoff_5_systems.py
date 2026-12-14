#!/usr/bin/env python3
"""Generador de prueba comparativa: 5 sistemas distintos de Shorts virales."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple

from src.audio_generator import EpisodeAudio, WordTiming, generate_episode_audio
from src.config import OUTPUT_DIR, Settings, VIDEO_HEIGHT, VIDEO_WIDTH, get_ffmpeg_binary
from src.motion_graphics import render_parallax_motion_clip
from src.sfx_generator import generate_ambient_music, generate_sfx_track
from src.story_generator import EpisodeScript, SceneBeat
from src.video_editor import _escape_ass, _format_ass_time, assemble_short_video

BAKEOFF_DIR = OUTPUT_DIR / "bakeoff"


def build_reference_reel_subtitles(words: List[WordTiming], out_ass: Path) -> Path:
    """Replica el estilo exacto de subtítulos del Reel de referencia:
    - Tercio superior (Alignment=8, MarginV=260)
    - Sans-serif limpio: palabras inactivas gris claro translúcido, palabra activa blanco sólido
    - Palabras largas/clave con recuadro azul sutil estilo editorial
    """
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {VIDEO_WIDTH}
PlayResY: {VIDEO_HEIGHT}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: RefTop,Helvetica Neue,72,&H40D8DEE9,&H00FFFFFF,&H800A1020,&H00000000,-1,0,0,0,100,100,0,0,1,3,2,8,90,90,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    chunks: List[List[WordTiming]] = []
    cur: List[WordTiming] = []
    for w in words:
        cur.append(w)
        char_len = sum(len(x.word) for x in cur) + len(cur) - 1
        if len(cur) >= 3 or char_len >= 18 or w.word.endswith((".", "!", "?", ",")):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)

    events: List[str] = []
    for chunk in chunks:
        for active_idx, active_w in enumerate(chunk):
            st = _format_ass_time(active_w.start)
            en = _format_ass_time(max(active_w.end, active_w.start + 0.08))
            parts: List[str] = []
            for i, item in enumerate(chunk):
                clean = _escape_ass(item.word)
                if i == active_idx:
                    # Palabra activa blanco brillante con ligero énfasis; azul/dorado si es clave
                    is_key = len(clean) >= 7 or any(ch.isdigit() for ch in clean)
                    if is_key:
                        parts.append(
                            f"{{\\c&H00FFFFFF&\\3c&H00E89B2D&\\bord6\\fscx106\\fscy106}}{clean}{{\\c&H40D8DEE9&\\3c&H800A1020&\\bord3\\fscx100\\fscy100}}"
                        )
                    else:
                        parts.append(
                            f"{{\\c&H00FFFFFF&\\fscx105\\fscy105}}{clean}{{\\c&H40D8DEE9&\\fscx100\\fscy100}}"
                        )
                else:
                    parts.append(clean)
            events.append(f"Dialogue: 0,{st},{en},RefTop,,0,0,0,,{' '.join(parts)}")

    out_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass


def assemble_custom_ref_video(
    genre: str,
    clip_paths: List[Path],
    episode: EpisodeScript,
    ep_audio: EpisodeAudio,
    work_dir: Path,
    final_mp4: Path,
) -> Path:
    ffmpeg_bin = get_ffmpeg_binary()
    concat_list = work_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in clip_paths) + "\n",
        encoding="utf-8",
    )
    video_no_audio = work_dir / "video_concat.mp4"
    subprocess.run(
        [ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(video_no_audio)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    build_reference_reel_subtitles(ep_audio.all_words, work_dir / "subtitles.ass")

    cue_points: List[Tuple[float, str]] = []
    cursor = 0.0
    for sc, sc_a in zip(episode.scenes, ep_audio.scene_audios):
        if cursor > 0.05:
            cue_points.append((max(0.0, cursor - 0.1), sc.sfx))
        cursor += sc_a.duration

    music_path = generate_ambient_music(genre, ep_audio.total_duration, work_dir / "music.wav")
    sfx_path = generate_sfx_track(cue_points, ep_audio.total_duration, work_dir / "sfx.wav")

    filter_complex = (
        "[0:v]ass=subtitles.ass[vout];"
        "[1:a]volume=1.35,dynaudnorm=f=150:g=15[voice];"
        "[2:a]volume=0.20,afade=t=in:st=0:d=0.6[music];"
        "[3:a]volume=0.40[sfx];"
        "[voice][music][sfx]amix=inputs=3:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]"
    )
    final_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            ffmpeg_bin, "-y",
            "-i", str(video_no_audio.resolve()),
            "-i", str(ep_audio.full_voice_path.resolve()),
            "-stream_loop", "-1", "-i", str(music_path.resolve()),
            "-i", str(sfx_path.resolve()),
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-shortest",
            str(final_mp4.resolve()),
        ],
        cwd=str(work_dir),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return final_mp4


SYSTEMS = [
    {
        "id": "s1_minimalista",
        "name": "Sistema 1 — Minimalista Siluetas Doradas (Estilo Reel de Referencia + Nano Banana)",
        "genre": "misterio",
        "voice": "es-MX-JorgeNeural",
        "subtitle_mode": "ref_minimal",
        "motion_mode": "kenburns",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="El tren de las 3:00 que solo aparece para quien está perdido (Parte 1/2)",
            hook="A las tres de la madrugada, un tren dorado aparece sin figurar en ningún mapa.",
            description="Misterio minimalista. Mira la Parte 2 en el perfil.",
            hashtags=["#Shorts", "#Misterio", "#Animacion"],
            scenes=[
                SceneBeat(1, "A las tres de la madrugada, un tren silencioso aparece en el andén vacío.", "", "zoom_in", "pulse"),
                SceneBeat(2, "No figura en ningún horario, pero sus luces doradas atraviesan la niebla.", "", "pan_right", "whoosh"),
                SceneBeat(3, "Cuando sus puertas se abren, todos los relojes de la estación se detienen.", "", "zoom_out", "chime"),
                SceneBeat(4, "Dentro viajan personas que estaban a punto de rendirse... ¿A dónde las lleva? Mira la Parte 2 en el perfil.", "", "pan_left", "pulse"),
            ],
        ),
    },
    {
        "id": "s2_3d_pixar",
        "name": "Sistema 2 — Animación 3D Pixar Cinematográfica (Nano Banana + Karaoke Dorado)",
        "genre": "humor",
        "voice": "es-MX-DaliaNeural",
        "subtitle_mode": "karaoke_gold",
        "motion_mode": "kenburns",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="El gato que se creía chef y salvó la panadería del barrio (Parte 1/2)",
            hook="La panadería estaba a punto de cerrar, hasta que su gato tomó el control.",
            description="Comedia en 3D. Mira la Parte 2 en el perfil.",
            hashtags=["#Shorts", "#Humor", "#Animacion3D"],
            scenes=[
                SceneBeat(1, "La panadería de Don Luis llevaba semanas vacía, hasta que su gato Bigotes asumió el mando.", "", "zoom_in", "pop"),
                SceneBeat(2, "Cada mañana se sentaba en la vitrina juzgando a los vecinos como un crítico profesional.", "", "pan_right", "whoosh"),
                SceneBeat(3, "Un día saltó sobre la masa fresca y dejó cuatro huellitas... y eso salvó el negocio. Mira la Parte 2 en el perfil.", "", "zoom_out", "chime"),
            ],
        ),
    },
    {
        "id": "s3_anime_ghibli",
        "name": "Sistema 3 — Anime 2D Studio Ghibli / Shinkai (Nano Banana + Voz Emotiva)",
        "genre": "esperanza",
        "voice": "es-ES-ElviraNeural",
        "subtitle_mode": "karaoke_gold",
        "motion_mode": "kenburns",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="Dejó una nota en un banco del parque y cambió un barrio entero (Parte 1/2)",
            hook="Clara estaba pasando el peor lunes de su año, hasta que dejó un pequeño dibujo.",
            description="Historia de esperanza en anime 2D.",
            hashtags=["#Shorts", "#Esperanza", "#Anime"],
            scenes=[
                SceneBeat(1, "Clara llevaba meses pensando que su sueño de ser ilustradora nunca despegaría.", "", "zoom_in", "whoosh"),
                SceneBeat(2, "Antes de irse del parque, dibujó un pequeño sol y escribió: hoy hiciste más de lo que crees.", "", "pan_right", "chime"),
                SceneBeat(3, "Escondió la nota bajo una piedrita pintada... sin imaginar quién la encontraría al día siguiente. Mira la Parte 2 en el perfil.", "", "zoom_out", "pulse"),
            ],
        ),
    },
    {
        "id": "s4_comic_neon",
        "name": "Sistema 4 — Novela Gráfica / Spider-Verse Neón (Nano Banana + Neón Cian)",
        "genre": "suspenso",
        "voice": "es-CO-GonzaloNeural",
        "subtitle_mode": "neon_cyan",
        "motion_mode": "kenburns",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="El guardia del museo vio algo imposible en la cámara 4 (Parte 1/2)",
            hook="A medianoche, el guardia del museo vio brillar una vitrina vacía en la cámara cuatro.",
            description="Suspenso ilustrado estilo novela gráfica.",
            hashtags=["#Shorts", "#Suspenso", "#Misterio"],
            scenes=[
                SceneBeat(1, "A medianoche, Tomás notó un destello imposible en la cámara cuatro del museo.", "", "zoom_in", "pulse"),
                SceneBeat(2, "La sala estaba cerrada con llave, pero algo brillaba junto a la vitrina antigua.", "", "pan_right", "whoosh"),
                SceneBeat(3, "Tomás tomó su linterna y entró solo al enorme corredor de mármol... ¿Qué encontró allí? Mira la Parte 2 en el perfil.", "", "zoom_out", "pulse"),
            ],
        ),
    },
    {
        "id": "s5_motion_2d_codigo",
        "name": "Sistema 5 — Motion Graphics 2D Paralaje Real 100% Código ($0 Infinito + Subtítulos Ref)",
        "genre": "misterio",
        "voice": "es-AR-TomasNeural",
        "subtitle_mode": "ref_minimal",
        "motion_mode": "parallax_2d",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="La noche en que una ciudad entera apagó todas sus luces (Parte 1/2)",
            hook="¿Qué pasaría si una ciudad entera apagara todas sus luces al mismo tiempo?",
            description="Animación 2D vectorial con paralaje real.",
            hashtags=["#Shorts", "#Misterio", "#Esperanza"],
            scenes=[
                SceneBeat(1, "¿Qué pasaría si una ciudad entera apagara todas sus luces por una sola noche?", "", "zoom_in", "pulse"),
                SceneBeat(2, "En un pequeño pueblo costero, un apagón silenció las pantallas justo al caer la noche.", "", "pan_right", "whoosh"),
                SceneBeat(3, "Al principio, cientos de vecinos salieron a las calles mirando el cielo oscuro en silencio.", "", "zoom_out", "whoosh"),
                SceneBeat(4, "Entonces ocurrió algo que nadie menor de treinta años había visto jamás.", "", "zoom_in", "chime"),
                SceneBeat(5, "Sobre los edificios apareció un río brillante de miles de estrellas cruzando el horizonte.", "", "pan_left", "chime"),
                SceneBeat(6, "Desde ese día apagan la ciudad cada año... pero lo que encontraron esa noche cambió todo. Parte 2 en el perfil.", "", "zoom_out", "pulse"),
            ],
        ),
    },
]


def main() -> None:
    settings = Settings()
    settings.tts_provider = "edge_tts"
    results: List[Dict[str, str]] = []

    for sys_cfg in SYSTEMS:
        sid = sys_cfg["id"]
        work_dir = BAKEOFF_DIR / sid
        work_dir.mkdir(parents=True, exist_ok=True)
        ep: EpisodeScript = sys_cfg["episode"]
        final_mp4 = BAKEOFF_DIR / f"{sid}.mp4"

        print(f"\n=== Renderizando {sys_cfg['name']} ===", flush=True)
        ep_audio = generate_episode_audio(
            genre=sys_cfg["genre"],
            episode=ep,
            work_dir=work_dir,
            settings=settings,
            voice_override=sys_cfg["voice"],
        )
        print(f"   -> Voz OK: {ep_audio.total_duration:.1f}s ({len(ep_audio.all_words)} palabras)", flush=True)

        if sys_cfg["motion_mode"] == "parallax_2d":
            clips_dir = work_dir / "clips"
            clips_dir.mkdir(parents=True, exist_ok=True)
            clip_paths: List[Path] = []
            for idx, sc_audio in enumerate(ep_audio.scene_audios):
                cp = clips_dir / f"motion_{idx+1:02d}.mp4"
                render_parallax_motion_clip(idx, sc_audio.duration, cp)
                clip_paths.append(cp)
            assemble_custom_ref_video(sys_cfg["genre"], clip_paths, ep, ep_audio, work_dir, final_mp4)
        else:
            img_paths = [work_dir / "images" / f"scene_{s.scene_number:02d}.png" for s in ep.scenes]
            missing = [str(p) for p in img_paths if not p.exists()]
            if missing:
                raise FileNotFoundError(f"Faltan imágenes para {sid}: {missing}")

            if sys_cfg["subtitle_mode"] == "ref_minimal":
                # Renderizar clips Ken Burns y aplicar subtítulos exactos del Reel de referencia
                from src.video_editor import _render_scene_clip
                ffmpeg_bin = get_ffmpeg_binary()
                clips_dir = work_dir / "clips"
                clips_dir.mkdir(parents=True, exist_ok=True)
                clip_paths = []
                for sc, ip, sc_a in zip(ep.scenes, img_paths, ep_audio.scene_audios):
                    cp = clips_dir / f"clip_{sc.scene_number:02d}.mp4"
                    _render_scene_clip(ip, sc_a.duration, sc.camera, cp, ffmpeg_bin)
                    clip_paths.append(cp)
                assemble_custom_ref_video(sys_cfg["genre"], clip_paths, ep, ep_audio, work_dir, final_mp4)
            else:
                assemble_short_video(
                    genre=sys_cfg["genre"],
                    episode=ep,
                    image_paths=img_paths,
                    episode_audio=ep_audio,
                    work_dir=work_dir,
                    final_output_path=final_mp4,
                    caption_style=sys_cfg["subtitle_mode"],
                )

        print(f"   -> LISTO: {final_mp4}", flush=True)
        results.append({"id": sid, "name": sys_cfg["name"], "duration": f"{ep_audio.total_duration:.1f}s", "video_path": str(final_mp4)})

    print("\n=== RESUMEN DE LOS 5 SISTEMAS ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
