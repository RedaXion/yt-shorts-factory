from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

from src.config import Settings

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def compute_next_publish_slots(
    count: int, settings: Settings, start_from: Optional[datetime] = None
) -> List[str]:
    """Calcula fechas UTC futuras (ISO 8601) para programar Partes 1, 2 y 3 automáticamente."""
    local_tz = timezone(timedelta(hours=settings.timezone_offset_hours))
    now_local = start_from.astimezone(local_tz) if start_from else datetime.now(local_tz)

    first_slot = now_local.replace(
        hour=settings.daily_publish_hour,
        minute=settings.daily_publish_minute,
        second=0,
        microsecond=0,
    )
    if first_slot <= now_local + timedelta(minutes=15):
        first_slot += timedelta(days=1)

    slots: List[str] = []
    for idx in range(count):
        slot_local = first_slot + timedelta(hours=settings.parts_gap_hours * idx)
        slot_utc = slot_local.astimezone(timezone.utc)
        slots.append(slot_utc.strftime("%Y-%m-%dT%H:%M:%SZ"))
    return slots


def get_youtube_service(settings: Settings):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if settings.youtube_token_file.exists():
        creds = Credentials.from_authorized_user_file(str(settings.youtube_token_file), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not settings.youtube_client_secrets.exists():
                raise FileNotFoundError(
                    f"No se encontró '{settings.youtube_client_secrets}'. "
                    "Descarga tus credenciales OAuth 2.0 desde Google Cloud Console (ver README.md)."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(settings.youtube_client_secrets), SCOPES
            )
            creds = flow.run_local_server(port=0)

        settings.youtube_token_file.parent.mkdir(parents=True, exist_ok=True)
        settings.youtube_token_file.write_text(creds.to_json(), encoding="utf-8")

    return build("youtube", "v3", credentials=creds)


def upload_scheduled_short(
    video_path: Path,
    title: str,
    description: str,
    hashtags: List[str],
    publish_at_utc: str,
    settings: Settings,
) -> Dict[str, str]:
    """Sube un YouTube Short y lo deja programado para publicarse en `publish_at_utc`."""
    from googleapiclient.http import MediaFileUpload

    if not video_path.exists():
        raise FileNotFoundError(f"Video no encontrado: {video_path}")

    youtube = get_youtube_service(settings)

    tags_clean = [h.lstrip("#") for h in hashtags]
    hashtag_line = " ".join(hashtags)
    full_description = f"{description.strip()}\n\n{hashtag_line}"
    safe_title = title.strip()[:95]
    if "#Shorts" not in safe_title and "#Shorts" not in full_description:
        full_description += " #Shorts"

    body = {
        "snippet": {
            "title": safe_title,
            "description": full_description,
            "tags": tags_clean,
            "categoryId": settings.youtube_category_id,
            "defaultLanguage": settings.channel_language,
            "defaultAudioLanguage": settings.channel_language,
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at_utc,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = request.next_chunk()

    return {
        "video_id": response["id"],
        "url": f"https://youtube.com/shorts/{response['id']}",
        "publish_at": publish_at_utc,
    }


def upload_pending_episodes(db, settings: Settings, dry_run: bool = False) -> List[Dict[str, str]]:
    """Sube y programa todos los episodios renderizados pendientes en la base de datos."""
    pending = db.list_ready_to_upload()
    if not pending:
        return []

    slots = compute_next_publish_slots(len(pending), settings)
    results: List[Dict[str, str]] = []

    for ep, publish_at in zip(pending, slots):
        hashtags = json.loads(ep["hashtags_json"])
        video_path = Path(ep["video_path"])
        if dry_run:
            results.append(
                {
                    "episode_id": str(ep["id"]),
                    "title": ep["title"],
                    "video_path": str(video_path),
                    "publish_at": publish_at,
                    "status": "dry_run",
                }
            )
            continue

        info = upload_scheduled_short(
            video_path=video_path,
            title=ep["title"],
            description=ep["description"],
            hashtags=hashtags,
            publish_at_utc=publish_at,
            settings=settings,
        )
        db.mark_uploaded(ep["id"], info["video_id"], publish_at)
        results.append(info)

    return results
