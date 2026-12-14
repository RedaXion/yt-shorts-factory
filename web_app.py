#!/usr/bin/env python3
"""Studio Web Local estilo Viblo AI para YT Shorts Factory ($0, sin dependencias extra)."""
from __future__ import annotations

import json
import mimetypes
import os
import random
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urlparse

from src.audio_generator import generate_episode_audio
from src.config import BASE_DIR, CAPTION_STYLES, GENRE_CONFIG, OUTPUT_DIR, Settings
from src.database import FactoryDB
from src.safety import validate_texts_safety
from src.story_generator import EpisodeScript, SceneBeat, generate_story_series
from src.video_editor import assemble_short_video
from src.visual_generator import generate_episode_visuals, regenerate_single_scene_image
from src.youtube_uploader import upload_pending_episodes

STATIC_DIR = BASE_DIR / "static"
STUDIO_STATE_PATH = BASE_DIR / "data" / "studio_project.json"

SPANISH_VOICES = [
    {"id": "es-ES-ElviraNeural", "label": "Elvira (España — Estilo Ghibli Emotiva)"},
    {"id": "es-MX-JorgeNeural", "label": "Jorge (México — Dinámico / Intriga)"},
    {"id": "es-MX-DaliaNeural", "label": "Dalia (México — Cálida / Humor)"},
    {"id": "es-ES-AlvaroNeural", "label": "Álvaro (España — Misterio)"},
]


def _load_project() -> Dict[str, Any]:
    if STUDIO_STATE_PATH.exists():
        return json.loads(STUDIO_STATE_PATH.read_text(encoding="utf-8"))
    return {}


def _save_project(project: Dict[str, Any]) -> None:
    STUDIO_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STUDIO_STATE_PATH.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_active_episode_dict(project: Dict[str, Any]) -> Dict[str, Any]:
    episodes = project.get("episodes") or ([project["episode"]] if "episode" in project else [])
    idx = int(project.get("active_part_index", 0))
    idx = max(0, min(idx, len(episodes) - 1))
    return episodes[idx]


def _episode_from_project(project: Dict[str, Any]) -> EpisodeScript:
    ep = _get_active_episode_dict(project)
    scenes = [
        SceneBeat(
            scene_number=int(s["scene_number"]),
            narration=s["narration"],
            visual_prompt=s["visual_prompt"],
            camera=s.get("camera", "zoom_in"),
            sfx=s.get("sfx", "whoosh"),
        )
        for s in ep["scenes"]
    ]
    return EpisodeScript(
        part_number=int(ep["part_number"]),
        total_parts=int(ep["total_parts"]),
        title=ep["title"],
        hook=ep.get("hook", scenes[0].narration if scenes else ""),
        description=ep.get("description", ""),
        hashtags=ep.get("hashtags", ["#Shorts"]),
        scenes=scenes,
    )


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, data: Any, status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _serve_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        ctype, _ = mimetypes.guess_type(str(path))
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self._serve_file(STATIC_DIR / "index.html")
            return

        if path == "/api/meta":
            self._send_json(
                {
                    "genres": {k: {"label": v["label"], "visual_family": v["visual_family"], "voice": v["voice"]} for k, v in GENRE_CONFIG.items()},
                    "caption_styles": CAPTION_STYLES,
                    "voices": SPANISH_VOICES,
                    "project": _load_project(),
                }
            )
            return

        if path.startswith("/media/"):
            rel = path[len("/media/") :]
            target = (OUTPUT_DIR / rel).resolve()
            if OUTPUT_DIR.resolve() not in target.parents:
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            self._serve_file(target)
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        settings = Settings()

        try:
            body = self._read_json()

            if path == "/api/script":
                genre = body.get("genre") or "misterio"
                parts = int(body.get("parts") or 2)
                topic = (body.get("topic") or "").strip() or None
                series = generate_story_series(settings=settings, genre=genre, num_parts=parts, topic_hint=topic)
                project = {
                    "slug": series.slug,
                    "series_title": series.title,
                    "genre": series.genre,
                    "total_parts": series.total_parts,
                    "character_sheet": series.character_sheet,
                    "voice": body.get("voice") or GENRE_CONFIG[series.genre]["voice"],
                    "caption_style": body.get("caption_style") or "karaoke_gold",
                    "active_part_index": 0,
                    "episodes": [e.to_dict() for e in series.episodes],
                    "video_urls": {},
                }
                _save_project(project)
                self._send_json({"ok": True, "project": project})
                return

            if path == "/api/project/save":
                project = body.get("project", {})
                ep = _get_active_episode_dict(project)
                texts = [project.get("character_sheet", ""), ep.get("title", "")]
                for s in ep.get("scenes", []):
                    texts.extend([s.get("narration", ""), s.get("visual_prompt", "")])
                safety = validate_texts_safety(texts)
                if not safety.is_safe:
                    self._send_json({"ok": False, "error": f"Contenido prohibido detectado: {safety.violations}"}, 400)
                    return
                _save_project(project)
                self._send_json({"ok": True, "project": project})
                return

            if path == "/api/scenes/generate-all":
                project = body.get("project") or _load_project()
                _save_project(project)
                ep = _episode_from_project(project)
                work_dir = OUTPUT_DIR / project["slug"] / f"part_{ep.part_number}"
                paths = generate_episode_visuals(
                    genre=project["genre"],
                    character_sheet=project["character_sheet"],
                    episode=ep,
                    work_dir=work_dir,
                    settings=settings,
                )
                urls = [f"/media/{project['slug']}/part_{ep.part_number}/images/{p.name}?v={random.randint(1,99999)}" for p in paths]
                self._send_json({"ok": True, "images": urls})
                return

            if path == "/api/scenes/regenerate":
                project = body.get("project") or _load_project()
                scene_number = int(body["scene_number"])
                skip_existing = bool(body.get("skip_existing", False))
                _save_project(project)
                ep = _episode_from_project(project)
                scene = next(s for s in ep.scenes if s.scene_number == scene_number)
                work_dir = OUTPUT_DIR / project["slug"] / f"part_{ep.part_number}" / "images"
                work_dir.mkdir(parents=True, exist_ok=True)
                out_path = work_dir / f"scene_{scene.scene_number:02d}.png"
                if not (skip_existing and out_path.exists() and out_path.stat().st_size > 20000):
                    regenerate_single_scene_image(
                        genre=project["genre"],
                        character_sheet=project["character_sheet"],
                        scene=scene,
                        out_path=out_path,
                        settings=settings,
                        seed_offset=random.randint(1, 50000),
                    )
                url = f"/media/{project['slug']}/part_{ep.part_number}/images/{out_path.name}?v={random.randint(1,99999)}"
                self._send_json({"ok": True, "scene_number": scene_number, "image_url": url})
                return

            if path == "/api/render":
                project = body.get("project") or _load_project()
                _save_project(project)
                ep = _episode_from_project(project)
                work_dir = OUTPUT_DIR / project["slug"] / f"part_{ep.part_number}"
                images = generate_episode_visuals(
                    genre=project["genre"],
                    character_sheet=project["character_sheet"],
                    episode=ep,
                    work_dir=work_dir,
                    settings=settings,
                )
                ep_audio = generate_episode_audio(
                    genre=project["genre"],
                    episode=ep,
                    work_dir=work_dir,
                    settings=settings,
                    voice_override=project.get("voice"),
                )
                final_mp4 = OUTPUT_DIR / f"{project['slug']}_parte_{ep.part_number}.mp4"
                assemble_short_video(
                    genre=project["genre"],
                    episode=ep,
                    image_paths=images,
                    episode_audio=ep_audio,
                    work_dir=work_dir,
                    final_output_path=final_mp4,
                    caption_style=project.get("caption_style", "karaoke_gold"),
                )
                db = FactoryDB()
                try:
                    series_id = db.create_series(
                        slug=f"{project['slug']}-{random.randint(100,999)}",
                        title=project["series_title"],
                        genre=project["genre"],
                        total_parts=ep.total_parts,
                        character_sheet=project["character_sheet"],
                    )
                    ep_id = db.upsert_episode(
                        series_id=series_id,
                        part_number=ep.part_number,
                        title=ep.title,
                        description=ep.description,
                        hashtags=ep.hashtags,
                        script_data=ep.to_dict(),
                    )
                    db.mark_rendered(ep_id, final_mp4)
                except Exception:
                    pass

                video_url = f"/media/{final_mp4.name}?v={random.randint(1,99999)}"
                project.setdefault("video_urls", {})[str(ep.part_number)] = video_url
                _save_project(project)
                self._send_json({"ok": True, "video_url": video_url, "duration": round(ep_audio.total_duration, 1)})
                return

            if path == "/api/youtube/schedule":
                dry_run = bool(body.get("dry_run", True))
                db = FactoryDB()
                res = upload_pending_episodes(db=db, settings=settings, dry_run=dry_run)
                self._send_json({"ok": True, "scheduled": res})
                return

            self.send_error(HTTPStatus.NOT_FOUND)
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, 500)


def run_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = ThreadingHTTPServer((host, port), StudioHandler)
    print(f"YT Shorts Studio (estilo Viblo AI) corriendo en http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server(port=int(os.getenv("STUDIO_PORT", "8765")))
