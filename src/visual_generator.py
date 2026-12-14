from __future__ import annotations

import base64
import hashlib
import io
import math
import random
import re
import time
from pathlib import Path
from typing import List, Tuple
from urllib.parse import quote

import requests
from PIL import Image, ImageDraw, ImageFilter

from src.config import GENRE_CONFIG, Settings, VIDEO_HEIGHT, VIDEO_WIDTH
from src.safety import validate_text_safety
from src.story_generator import EpisodeScript, SceneBeat


GENRE_PALETTES = {
    "humor": [(255, 168, 76), (255, 99, 132), (255, 226, 138)],
    "alegria": [(255, 195, 85), (255, 128, 102), (255, 240, 179)],
    "esperanza": [(255, 176, 97), (98, 152, 232), (255, 224, 163)],
    "misterio": [(24, 34, 68), (54, 72, 128), (242, 184, 92)],
    "suspenso": [(28, 32, 46), (78, 56, 98), (240, 138, 75)],
}


def build_full_visual_prompt(genre: str, character_sheet: str, scene: SceneBeat) -> str:
    # Colocar el estilo artístico PRIMERO mejora drásticamente la consistencia en modelos Flux
    style = GENRE_CONFIG[genre]["style_prompt"]
    prompt = f"{style}. Scene: {scene.visual_prompt}. Consistent main character: {character_sheet}."
    safety = validate_text_safety(prompt)
    if not safety.is_safe:
        raise ValueError(f"Prompt visual bloqueado por seguridad: {safety.violations}")
    return prompt


def regenerate_single_scene_image(
    genre: str,
    character_sheet: str,
    scene: SceneBeat,
    out_path: Path,
    settings: Settings,
    seed_offset: int = 0,
) -> Path:
    """Regenera una única escena con nueva semilla (usado en el Studio web tipo Viblo)."""
    prompt = build_full_visual_prompt(genre, character_sheet, scene)
    base_seed = int(hashlib.sha256(character_sheet.encode("utf-8")).hexdigest()[:8], 16) % 100000
    seed = base_seed + scene.scene_number * 13 + seed_offset

    if settings.image_provider == "gemini":
        ok = _generate_gemini_image(prompt, out_path, settings.gemini_api_key)
        if not ok and settings.cloudflare_account_id and settings.cloudflare_api_token:
            ok = _generate_cloudflare_image(prompt, out_path, settings.cloudflare_account_id, settings.cloudflare_api_token, steps=8)
        if not ok:
            raise RuntimeError("No se pudo regenerar la escena con Gemini ni Cloudflare.")
    elif settings.image_provider == "cloudflare":
        ok = _generate_cloudflare_image(
            prompt, out_path, settings.cloudflare_account_id, settings.cloudflare_api_token
        )
        if not ok:
            raise RuntimeError("No se pudo regenerar la escena en Cloudflare Workers AI.")
    elif settings.image_provider == "pollinations":
        ok = _generate_pollinations_image(prompt, seed, out_path, api_key=settings.pollinations_api_key)
        if not ok:
            raise RuntimeError("No se pudo regenerar la escena en Pollinations.")
    elif settings.image_provider == "huggingface":
        ok = _generate_huggingface_image(prompt, out_path, hf_token=settings.hf_token)
        if not ok:
            raise RuntimeError("No se pudo regenerar la escena en HuggingFace.")
    else:
        _render_local_cinematic_card(genre, scene, seed, out_path)
    return out_path


def _save_vertical_image(raw_bytes: bytes, out_path: Path, trim_bottom_pct: float = 0.0) -> None:
    img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    if trim_bottom_pct > 0:
        w, h = img.size
        crop_h = int(h * (1.0 - trim_bottom_pct))
        img = img.crop((0, 0, w, crop_h))
    # Ajuste exacto a 9:16 (1080x1920) sin deformar
    target_ratio = VIDEO_WIDTH / float(VIDEO_HEIGHT)
    w, h = img.size
    src_ratio = w / float(h)
    if src_ratio > target_ratio:
        new_w = int(h * target_ratio)
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / target_ratio)
        top = (h - new_h) // 2
        img = img.crop((0, top, w, top + new_h))
    img = img.resize((VIDEO_WIDTH, VIDEO_HEIGHT), Image.Resampling.LANCZOS)
    img.save(out_path, format="PNG")


def _generate_pollinations_image(prompt: str, seed: int, out_path: Path, api_key: str = "") -> bool:
    encoded = quote(prompt, safe="")
    url = (
        f"https://image.pollinations.ai/prompt/{encoded}"
        f"?width=768&height=1344&model=flux&nologo=true&seed={seed}"
    )
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    for attempt in range(5):
        try:
            resp = requests.get(url, headers=headers, timeout=75)
            ctype = resp.headers.get("content-type", "")
            if resp.status_code == 200 and "image" in ctype and len(resp.content) > 8000:
                # Si es modo gratuito anónimo, recorta el 5.5% inferior para mantener el encuadre 100% limpio
                trim = 0.0 if api_key else 0.055
                _save_vertical_image(resp.content, out_path, trim_bottom_pct=trim)
                return True
            if resp.status_code in (402, 429):
                m = re.search(r"Retry after\s+(\d+)s", resp.text, re.IGNORECASE)
                wait_s = int(m.group(1)) + 2 if m else 47
                print(f"      (límite gratuito de Pollinations: esperando {wait_s}s automáticamente...)", flush=True)
                time.sleep(wait_s)
                continue
        except Exception:
            pass
        time.sleep(3.0 * (attempt + 1))
    return False


def _generate_gemini_image(prompt: str, out_path: Path, api_key: str) -> bool:
    """Genera ilustración estilo Nano Banana / Gemini Imagen con altísima consistencia."""
    if not api_key:
        return False
    models = ["gemini-2.0-flash-exp-image-generation", "gemini-2.5-flash-image-preview"]
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": f"Generate a vertical 9:16 image: {prompt}"}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
        }
        try:
            resp = requests.post(url, json=payload, timeout=75)
            if resp.status_code == 200:
                parts = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                for p in parts:
                    inline = p.get("inlineData") or p.get("inline_data")
                    if inline and inline.get("data"):
                        _save_vertical_image(base64.b64decode(inline["data"]), out_path)
                        return True
        except Exception:
            pass
    return False


def _generate_cloudflare_image(prompt: str, out_path: Path, account_id: str, api_token: str, steps: int = 8) -> bool:
    if not account_id or not api_token:
        raise RuntimeError("Faltan CLOUDFLARE_ACCOUNT_ID o CLOUDFLARE_API_TOKEN en .env")
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    headers = {"Authorization": f"Bearer {api_token}", "Content-Type": "application/json"}
    payload = {"prompt": prompt, "steps": max(1, min(8, steps))}
    for attempt in range(3):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=75)
            if resp.status_code == 200:
                ctype = resp.headers.get("content-type", "")
                if "application/json" in ctype:
                    b64_img = resp.json().get("result", {}).get("image")
                    if b64_img:
                        _save_vertical_image(base64.b64decode(b64_img), out_path)
                        return True
                elif len(resp.content) > 8000:
                    _save_vertical_image(resp.content, out_path)
                    return True
        except Exception:
            pass
        time.sleep(2.0 * (attempt + 1))
    return False


def _generate_huggingface_image(prompt: str, out_path: Path, hf_token: str) -> bool:
    if not hf_token:
        raise RuntimeError("Falta HF_TOKEN en .env para IMAGE_PROVIDER=huggingface")
    url = "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell"
    headers = {"Authorization": f"Bearer {hf_token}", "Content-Type": "application/json"}
    payload = {"inputs": prompt, "parameters": {"width": 768, "height": 1344}}
    for attempt in range(3):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=75)
            ctype = resp.headers.get("content-type", "")
            if resp.status_code == 200 and "image" in ctype and len(resp.content) > 8000:
                _save_vertical_image(resp.content, out_path)
                return True
        except Exception:
            pass
        time.sleep(3.0 * (attempt + 1))
    return False


def _render_local_cinematic_card(genre: str, scene: SceneBeat, seed: int, out_path: Path) -> None:
    """Respaldo visual estilizado 100% local (útil en pruebas offline o si falla la red)."""
    rng = random.Random(seed)
    c1, c2, accent = GENRE_PALETTES.get(genre, GENRE_PALETTES["misterio"])

    # Gradiente vertical cinematográfico
    img = Image.new("RGB", (VIDEO_WIDTH, VIDEO_HEIGHT), c1)
    pixels = img.load()
    for y in range(VIDEO_HEIGHT):
        t = y / float(VIDEO_HEIGHT - 1)
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        for x in range(VIDEO_WIDTH):
            pixels[x, y] = (r, g, b)

    # Capa de iluminación bokeh y formas atmosféricas
    overlay = Image.new("RGBA", (VIDEO_WIDTH, VIDEO_HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Halo central cálido
    cx = int(VIDEO_WIDTH * rng.uniform(0.35, 0.65))
    cy = int(VIDEO_HEIGHT * rng.uniform(0.28, 0.55))
    radius = int(VIDEO_WIDTH * rng.uniform(0.35, 0.52))
    draw.ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius),
        fill=(accent[0], accent[1], accent[2], 70),
    )

    # Partículas luminosas
    for _ in range(28):
        px = rng.randint(40, VIDEO_WIDTH - 40)
        py = rng.randint(80, VIDEO_HEIGHT - 220)
        pr = rng.randint(10, 65)
        alpha = rng.randint(25, 85)
        draw.ellipse(
            (px - pr, py - pr, px + pr, py + pr),
            fill=(accent[0], accent[1], accent[2], alpha),
        )

    # Silueta estilizada de horizonte/colinas para dar profundidad al Ken Burns
    horizon_y = int(VIDEO_HEIGHT * rng.uniform(0.66, 0.76))
    pts: List[Tuple[int, int]] = [(0, VIDEO_HEIGHT), (0, horizon_y)]
    for step in range(1, 12):
        x = int(step * VIDEO_WIDTH / 11)
        wave = int(math.sin(step * 0.7 + scene.scene_number) * 55)
        pts.append((x, horizon_y + wave))
    pts.append((VIDEO_WIDTH, VIDEO_HEIGHT))
    dark_sil = (max(0, c1[0] - 25), max(0, c1[1] - 25), max(0, c1[2] - 20), 210)
    draw.polygon(pts, fill=dark_sil)

    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=18))
    combined = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    combined.save(out_path, format="PNG")


def generate_episode_visuals(
    genre: str,
    character_sheet: str,
    episode: EpisodeScript,
    work_dir: Path,
    settings: Settings,
) -> List[Path]:
    """Genera las imágenes 9:16 para cada escena manteniendo consistencia de personaje y estilo."""
    images_dir = work_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)

    # Semilla base derivada de la hoja de personaje para reforzar consistencia visual
    base_seed = int(hashlib.sha256(character_sheet.encode("utf-8")).hexdigest()[:8], 16) % 100000

    image_paths: List[Path] = []
    for scene in episode.scenes:
        out_path = images_dir / f"scene_{scene.scene_number:02d}.png"
        prompt = build_full_visual_prompt(genre, character_sheet, scene)
        seed = base_seed + episode.part_number * 100 + scene.scene_number

        if out_path.exists() and out_path.stat().st_size > 20000 and settings.image_provider != "local_card":
            print(f"   -> Escena {scene.scene_number}/{len(episode.scenes)}: reutilizando ilustración existente.", flush=True)
            image_paths.append(out_path)
            continue

        if settings.image_provider == "gemini":
            print(f"   -> Escena {scene.scene_number}/{len(episode.scenes)}: generando ilustración IA (Gemini/Nano Banana)...", flush=True)
            generated = _generate_gemini_image(prompt, out_path, settings.gemini_api_key)
            if not generated and settings.cloudflare_account_id and settings.cloudflare_api_token:
                print("      (respaldo automático a Cloudflare FLUX 8-steps...)", flush=True)
                generated = _generate_cloudflare_image(
                    prompt, out_path, settings.cloudflare_account_id, settings.cloudflare_api_token, steps=8
                )
            if not generated:
                raise RuntimeError(f"No se pudo generar la imagen IA de la escena {scene.scene_number}.")
        elif settings.image_provider == "cloudflare":
            print(f"   -> Escena {scene.scene_number}/{len(episode.scenes)}: generando ilustración IA (Cloudflare FLUX)...", flush=True)
            generated = _generate_cloudflare_image(
                prompt, out_path, settings.cloudflare_account_id, settings.cloudflare_api_token
            )
            if not generated:
                raise RuntimeError(
                    f"No se pudo generar la imagen IA de la escena {scene.scene_number} en Cloudflare."
                )
        elif settings.image_provider == "pollinations":
            print(f"   -> Escena {scene.scene_number}/{len(episode.scenes)}: generando ilustración IA (Pollinations Flux)...", flush=True)
            generated = _generate_pollinations_image(prompt, seed, out_path, api_key=settings.pollinations_api_key)
            if not generated:
                raise RuntimeError(
                    f"No se pudo generar la imagen IA de la escena {scene.scene_number} en Pollinations."
                )
        elif settings.image_provider == "huggingface":
            print(f"   -> Escena {scene.scene_number}/{len(episode.scenes)}: generando ilustración IA (HuggingFace FLUX)...", flush=True)
            generated = _generate_huggingface_image(prompt, out_path, hf_token=settings.hf_token)
            if not generated:
                raise RuntimeError(
                    f"No se pudo generar la imagen IA de la escena {scene.scene_number} en HuggingFace."
                )
        else:
            _render_local_cinematic_card(genre, scene, seed, out_path)

        image_paths.append(out_path)

    return image_paths
