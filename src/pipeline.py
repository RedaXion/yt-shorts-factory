from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from src.audio_generator import generate_episode_audio
from src.config import GENRE_CONFIG, OUTPUT_DIR, Settings
from src.database import FactoryDB
from src.story_generator import generate_story_series
from src.video_editor import assemble_short_video
from src.visual_generator import generate_episode_visuals


def produce_series(
    settings: Settings,
    db: FactoryDB,
    genre: Optional[str] = None,
    num_parts: Optional[int] = None,
    topic_hint: Optional[str] = None,
    only_part: Optional[int] = None,
) -> List[Dict[str, str]]:
    """Genera guión, visuales, voz, subtítulos y video final MP4 9:16 para una serie."""
    used_slugs = db.get_used_slugs()
    last_genre = db.get_last_genre()

    series = generate_story_series(
        settings=settings,
        genre=genre,
        num_parts=num_parts,
        topic_hint=topic_hint,
        used_slugs=used_slugs,
        last_genre=last_genre,
    )

    series_id = db.create_series(
        slug=series.slug,
        title=series.title,
        genre=series.genre,
        total_parts=series.total_parts,
        character_sheet=series.character_sheet,
    )

    style_family = GENRE_CONFIG[series.genre]["visual_family"].upper()
    print(f"\n=== Serie generada: '{series.title}' ===")
    print(f"Género: {GENRE_CONFIG[series.genre]['label']} | Estilo: {style_family} | Partes: {series.total_parts}")
    print(f"Hoja de personaje: {series.character_sheet}\n")

    rendered: List[Dict[str, str]] = []
    for ep in series.episodes:
        if only_part is not None and ep.part_number != only_part:
            continue

        ep_id = db.upsert_episode(
            series_id=series_id,
            part_number=ep.part_number,
            title=ep.title,
            description=ep.description,
            hashtags=ep.hashtags,
            script_data=ep.to_dict(),
        )

        work_dir = OUTPUT_DIR / series.slug / f"part_{ep.part_number}"
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "script.json").write_text(
            json.dumps(ep.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )

        print(f"[Parte {ep.part_number}/{series.total_parts}] Generando voz y timestamps...")
        ep_audio = generate_episode_audio(
            genre=series.genre, episode=ep, work_dir=work_dir, settings=settings
        )
        print(f"   -> Duración de audio: {ep_audio.total_duration:.1f}s ({len(ep_audio.all_words)} palabras)")

        print(f"[Parte {ep.part_number}/{series.total_parts}] Generando {len(ep.scenes)} escenas visuales ({style_family})...")
        images = generate_episode_visuals(
            genre=series.genre,
            character_sheet=series.character_sheet,
            episode=ep,
            work_dir=work_dir,
            settings=settings,
        )

        final_mp4 = OUTPUT_DIR / f"{series.slug}_parte_{ep.part_number}.mp4"
        print(f"[Parte {ep.part_number}/{series.total_parts}] Ensamblando video 9:16 con Ken Burns, subtítulos y SFX...")
        assemble_short_video(
            genre=series.genre,
            episode=ep,
            image_paths=images,
            episode_audio=ep_audio,
            work_dir=work_dir,
            final_output_path=final_mp4,
            caption_style=settings.caption_style,
        )

        db.mark_rendered(ep_id, final_mp4)
        print(f"   -> LISTO: {final_mp4}\n")
        rendered.append(
            {
                "episode_id": str(ep_id),
                "title": ep.title,
                "genre": series.genre,
                "duration": f"{ep_audio.total_duration:.1f}s",
                "video_path": str(final_mp4),
            }
        )

    return rendered
