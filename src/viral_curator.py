"""Agente Curador Viral — Evalúa los candidatos generados cada hora y sube el mejor cada 3 horas."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

import requests

from src.config import Settings
from src.database import FactoryDB
from src.safety import validate_text_safety
from src.tiktok_uploader import upload_to_tiktok_if_configured
from src.youtube_uploader import compute_next_publish_slots, upload_scheduled_short


@dataclass
class ViralEvaluation:
    episode_id: int
    title: str
    score: float
    reason: str
    video_path: str


def _heuristic_score(ep: Dict[str, Any]) -> tuple[float, str]:
    script = json.loads(ep["script_json"])
    scenes = script.get("scenes", [])
    full_text = " ".join(s.get("narration", "") for s in scenes)
    word_count = len(full_text.split())

    score = 50.0
    notes: List[str] = []

    # 1. Densidad de escenas (12-16 escenas rápidas = alta retención)
    if 12 <= len(scenes) <= 16:
        score += 18.0
        notes.append(f"ritmo viral ({len(scenes)} escenas)")
    elif len(scenes) >= 8:
        score += 10.0

    # 2. Longitud óptima de historia (135-185 palabras ≈ 48-58s)
    if 135 <= word_count <= 185:
        score += 16.0
        notes.append(f"duración óptima ({word_count} palabras)")
    elif 95 <= word_count < 135:
        score += 8.0

    # 3. Gancho e intriga en el título / escena 1
    hook = (scenes[0].get("narration", "") if scenes else "").lower()
    if any(k in hook for k in ("?", "nadie", "imposible", "secreto", "nunca", "medianoche", "minuto", "desaparec")):
        score += 10.0
        notes.append("gancho de intriga fuerte")

    # 4. Cliffhanger hacia el perfil
    last_line = (scenes[-1].get("narration", "") if scenes else "").lower()
    if "parte" in last_line or "perfil" in last_line or "?" in last_line:
        score += 6.0
        notes.append("cierre con cliffhanger")

    # 5. Penalización total si falla seguridad
    if not validate_text_safety(ep["title"] + " " + full_text).is_safe:
        return 0.0, "Rechazado por filtro de seguridad"

    return min(100.0, score), ", ".join(notes) or "Estructura sólida"


def _llm_viral_score(ep: Dict[str, Any], settings: Settings) -> tuple[float, str]:
    """Evalúa potencial viral usando IA (Gemini / Groq / Pollinations) con respaldo heurístico."""
    base_score, base_reason = _heuristic_score(ep)
    if base_score == 0.0:
        return 0.0, base_reason

    script = json.loads(ep["script_json"])
    scenes = script.get("scenes", [])
    narration = " ".join(s.get("narration", "") for s in scenes)
    prompt = (
        "Eres un Director Creativo experto en viralidad de YouTube Shorts. "
        "Evalúa este Short del 0 al 100 según: gancho en los primeros 3 segundos, nivel de intriga, "
        "retención y deseo de entrar al perfil a ver la siguiente parte.\n"
        f"Título: {ep['title']}\nGénero: {ep['genre']}\nGuión: {narration}\n\n"
        'Responde SOLO JSON válido: {"score": 88, "reason": "Explica en 1 frase breve por qué es viral"}'
    )

    try:
        if settings.gemini_api_key:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
            )
            r = requests.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}},
                timeout=25,
            )
            r.raise_for_status()
            data = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        else:
            r = requests.post(
                "https://text.pollinations.ai/openai",
                json={
                    "model": "openai",
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                },
                timeout=25,
            )
            r.raise_for_status()
            data = json.loads(r.json()["choices"][0]["message"]["content"])

        llm_score = float(data.get("score", base_score))
        llm_reason = str(data.get("reason", base_reason)).strip()
        # Combina 60% criterio IA + 40% métricas objetivas de ritmo/duración
        final_score = round(0.6 * llm_score + 0.4 * base_score, 1)
        return final_score, llm_reason
    except Exception:
        return round(base_score, 1), base_reason


def curate_and_publish_best(
    db: FactoryDB,
    settings: Settings,
    top_k: int = 1,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Evalúa todos los candidatos pendientes, sube los `top_k` más virales y archiva el resto."""
    candidates = db.list_ready_to_upload()
    if not candidates:
        return {"evaluated": 0, "winners": [], "archived": 0}

    evaluations: List[tuple[Dict[str, Any], float, str]] = []
    for ep in candidates:
        if not ep.get("video_path") or not Path(ep["video_path"]).exists():
            continue
        score, reason = _llm_viral_score(ep, settings)
        evaluations.append((ep, score, reason))

    evaluations.sort(key=lambda x: x[1], reverse=True)
    winners = evaluations[:top_k]
    losers = evaluations[top_k:]

    # Archivar los que no ganaron esta ventana de 3 horas
    for ep, score, reason in losers:
        db.update_curation_score(ep["id"], score, reason, archive=True)

    slots = compute_next_publish_slots(len(winners), settings)
    published: List[Dict[str, Any]] = []

    for (ep, score, reason), publish_at in zip(winners, slots):
        db.update_curation_score(ep["id"], score, reason, archive=False)
        hashtags = json.loads(ep["hashtags_json"])
        if dry_run:
            published.append(
                {
                    "episode_id": ep["id"],
                    "title": ep["title"],
                    "viral_score": score,
                    "reason": reason,
                    "publish_at": publish_at,
                    "status": "dry_run_winner",
                }
            )
            continue

        info = upload_scheduled_short(
            video_path=Path(ep["video_path"]),
            title=ep["title"],
            description=ep["description"],
            hashtags=hashtags,
            publish_at_utc=publish_at,
            settings=settings,
        )
        db.mark_uploaded(ep["id"], info["video_id"], publish_at)

        # Publicación paralela automática en TikTok (no interrumpe YouTube si TikTok falla o no está configurado)
        try:
            tiktok_res = upload_to_tiktok_if_configured(
                video_path=Path(ep["video_path"]),
                title=ep["title"],
                description=ep["description"],
                hashtags=hashtags,
                dry_run=dry_run,
            )
        except Exception as tk_exc:
            tiktok_res = {"status": "error", "error": str(tk_exc)}

        published.append(
            {
                "episode_id": ep["id"],
                "title": ep["title"],
                "viral_score": score,
                "reason": reason,
                "youtube_url": info["url"],
                "publish_at": publish_at,
                "tiktok": tiktok_res,
            }
        )

    return {
        "evaluated": len(evaluations),
        "winners": published,
        "archived": len(losers),
    }
