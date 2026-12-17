"""Publicador automático para TikTok (100% desatendido, sin autorizar cada video en el celular).

Soporta 3 modos automáticos (en orden de prioridad según los secretos configurados):
1. Upload-Post API (RECOMENDADO — ya auditado por TikTok, publica directo en PÚBLICO):
   - UPLOAD_POST_API_KEY
   - UPLOAD_POST_USER  (tu perfil conectado en upload-post.com)
2. Ayrshare API (ya auditado por TikTok, publica directo en PÚBLICO):
   - AYRSHARE_API_KEY
3. TikTok Official Content Posting API (Direct Post):
   - TIKTOK_ACCESS_TOKEN
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests


def _build_tiktok_caption(title: str, description: str, hashtags: List[str]) -> str:
    base_tags = [h for h in hashtags if h.lower() != "#shorts"]
    extra = ["#fyp", "#parati", "#historia", "#animacion"]
    merged = list(dict.fromkeys(base_tags + extra))
    caption = f"{title.strip()}\n\n{' '.join(merged)}"
    return caption[:2100]


def _upload_via_upload_post(video_path: Path, caption: str, api_key: str, user_handle: str) -> Dict[str, Any]:
    url = "https://api.upload-post.com/api/upload"
    headers = {"Authorization": f"Apikey {api_key}"}
    with open(video_path, "rb") as f:
        files = {"video": (video_path.name, f, "video/mp4")}
        data = {
            "user": user_handle,
            "title": caption,
            "platform[]": "tiktok",
            "privacy_level": "PUBLIC_TO_EVERYONE",
        }
        resp = requests.post(url, headers=headers, data=data, files=files, timeout=180)
    resp.raise_for_status()
    return {"provider": "upload-post", "status": "published", "response": resp.json()}


def _upload_via_tiktok_direct_api(video_path: Path, caption: str, access_token: str) -> Dict[str, Any]:
    size = video_path.stat().st_size
    init_url = "https://open.tiktokapis.com/v2/post/publish/video/init/"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
    }
    payload = {
        "post_info": {
            "title": caption[:150],
            "privacy_level": "PUBLIC_TO_EVERYONE",
            "disable_duet": False,
            "disable_comment": False,
            "disable_stitch": False,
        },
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": size,
            "chunk_size": size,
            "total_chunk_count": 1,
        },
    }
    init_resp = requests.post(init_url, headers=headers, json=payload, timeout=45)
    init_resp.raise_for_status()
    data = init_resp.json().get("data", {})
    upload_url = data.get("upload_url")
    publish_id = data.get("publish_id")
    if not upload_url:
        raise RuntimeError(f"TikTok API no devolvió upload_url: {init_resp.text[:300]}")

    with open(video_path, "rb") as f:
        raw = f.read()
    put_headers = {
        "Content-Type": "video/mp4",
        "Content-Length": str(size),
        "Content-Range": f"bytes 0-{size - 1}/{size}",
    }
    put_resp = requests.put(upload_url, headers=put_headers, data=raw, timeout=180)
    put_resp.raise_for_status()
    return {"provider": "tiktok-direct-api", "status": "published", "publish_id": publish_id}


def upload_to_tiktok_if_configured(
    video_path: Path,
    title: str,
    description: str,
    hashtags: List[str],
    dry_run: bool = False,
) -> Optional[Dict[str, Any]]:
    """Publica automáticamente en TikTok si existe algún proveedor configurado en variables de entorno."""
    upload_post_key = os.getenv("UPLOAD_POST_API_KEY", "").strip()
    upload_post_user = os.getenv("UPLOAD_POST_USER", "").strip()
    tiktok_token = os.getenv("TIKTOK_ACCESS_TOKEN", "").strip()

    if not (upload_post_key and upload_post_user) and not tiktok_token:
        return {"status": "skipped", "reason": "No TikTok credentials configured yet"}

    caption = _build_tiktok_caption(title, description, hashtags)
    if dry_run:
        return {"status": "dry_run", "caption": caption[:120]}

    if upload_post_key and upload_post_user:
        return _upload_via_upload_post(video_path, caption, upload_post_key, upload_post_user)

    return _upload_via_tiktok_direct_api(video_path, caption, tiktok_token)
