"""Motor de Motion Graphics 2D vectorial con paralaje real (Sistema 5 — $0 infinito).

Inspirado en el estilo viral del Reel de referencia:
- Cielo nocturno azul índigo profundo con estrellas parpadeantes
- Nubes luminosas con desplazamiento horizontal continuo
- Haz de luz dorado pulsante en el horizonte
- Siluetas geométricas minimalistas con borde dorado brillante y paralaje de cámara
"""
from __future__ import annotations

import math
import random
import subprocess
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFilter

from src.config import VIDEO_FPS, VIDEO_HEIGHT, VIDEO_WIDTH, get_ffmpeg_binary


def _make_sky_layer(w: int, h: int) -> Image.Image:
    img = Image.new("RGB", (w, h), (10, 16, 36))
    px = img.load()
    for y in range(h):
        t = y / float(h - 1)
        # Gradiente azul medianoche -> índigo profundo -> casi negro abajo
        if t < 0.55:
            k = t / 0.55
            r = int(10 * (1 - k) + 28 * k)
            g = int(16 * (1 - k) + 38 * k)
            b = int(38 * (1 - k) + 68 * k)
        else:
            k = (t - 0.55) / 0.45
            r = int(28 * (1 - k) + 7 * k)
            g = int(38 * (1 - k) + 10 * k)
            b = int(68 * (1 - k) + 18 * k)
        for x in range(w):
            px[x, y] = (r, g, b)
    return img


def _make_cloud_layer(w: int, h: int, seed: int = 7) -> Image.Image:
    rng = random.Random(seed)
    layer = Image.new("RGBA", (w * 2, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    band_y = int(h * 0.42)
    for _ in range(36):
        cx = rng.randint(0, w * 2)
        cy = band_y + rng.randint(-120, 140)
        rx = rng.randint(140, 340)
        ry = rng.randint(55, 130)
        alpha = rng.randint(25, 68)
        draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(215, 200, 178, alpha))
    return layer.filter(ImageFilter.GaussianBlur(radius=38))


def _make_city_skyline(w: int, h: int, seed: int = 11) -> Image.Image:
    rng = random.Random(seed)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    base_y = int(h * 0.72)
    x = 0
    while x < w:
        bw = rng.randint(70, 145)
        bh = rng.randint(150, 340)
        top = base_y - bh
        draw.rectangle((x, top, x + bw - 6, base_y + 220), fill=(15, 22, 42, 235))
        # Ventanas iluminadas cálidas
        for wy in range(top + 20, base_y - 30, 26):
            for wx in range(x + 12, x + bw - 22, 22):
                if rng.random() > 0.42:
                    draw.rectangle((wx, wy, wx + 10, wy + 14), fill=(248, 212, 132, rng.randint(140, 230)))
        x += bw
    return layer


def _draw_glowing_figure(draw: ImageDraw.ImageDraw, cx: int, bottom_y: int, scale: float) -> None:
    """Dibuja una silueta minimalista con borde dorado luminoso estilo Reel de referencia."""
    head_r = int(24 * scale)
    body_w = int(68 * scale)
    body_h = int(195 * scale)
    top_body = bottom_y - body_h
    head_cy = top_body - head_r + int(4 * scale)

    # Contorno dorado luminoso
    glow = (252, 218, 150, 220)
    fill = (16, 24, 46, 255)
    pad = max(2, int(4 * scale))

    # Cuerpo trapezoidal suave
    poly_glow = [
        (cx - body_w // 2 - pad, bottom_y + pad),
        (cx - int(body_w * 0.36) - pad, top_body - pad),
        (cx + int(body_w * 0.36) + pad, top_body - pad),
        (cx + body_w // 2 + pad, bottom_y + pad),
    ]
    poly_fill = [
        (cx - body_w // 2, bottom_y),
        (cx - int(body_w * 0.36), top_body),
        (cx + int(body_w * 0.36), top_body),
        (cx + body_w // 2, bottom_y),
    ]
    draw.polygon(poly_glow, fill=glow)
    draw.ellipse((cx - head_r - pad, head_cy - head_r - pad, cx + head_r + pad, head_cy + head_r + pad), fill=glow)
    draw.polygon(poly_fill, fill=fill)
    draw.ellipse((cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r), fill=fill)


def _make_foreground_scene(w: int, h: int, scene_idx: int) -> Image.Image:
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    base_y = int(h * 0.80)

    if scene_idx % 3 == 0:
        # Multitud de siluetas mirando el horizonte iluminado (idéntico al encuadre del Reel)
        specs = [
            (150, base_y - 30, 0.85), (320, base_y - 40, 0.78), (520, base_y - 35, 0.82),
            (720, base_y - 42, 0.76), (910, base_y - 28, 0.86),
            (230, base_y + 45, 1.15), (460, base_y + 55, 1.22), (690, base_y + 40, 1.12),
            (860, base_y + 60, 1.18),
        ]
        for cx, by, sc in specs:
            _draw_glowing_figure(draw, cx, by, sc)
    elif scene_idx % 3 == 1:
        # Protagonista solitario elevado frente a un gran haz de luz
        _draw_glowing_figure(draw, w // 2, base_y + 70, 1.55)
    else:
        # Dos siluetas frente a frente bajo una estrella/luz central
        _draw_glowing_figure(draw, int(w * 0.34), base_y + 55, 1.28)
        _draw_glowing_figure(draw, int(w * 0.66), base_y + 55, 1.28)

    return layer


def render_parallax_motion_clip(
    scene_idx: int, duration: float, out_mp4: Path, fps: int = VIDEO_FPS
) -> Path:
    """Renderiza un clip 9:16 con animación 2D real (nubes móviles, luz pulsante, paralaje)."""
    # Renderizamos a 540x960 y escalamos limpiamente a 1080x1920 en FFmpeg para máxima velocidad
    rw, rh = 540, 960
    sky = _make_sky_layer(rw, rh).convert("RGBA")
    clouds = _make_cloud_layer(rw, rh, seed=10 + scene_idx)
    city = _make_city_skyline(rw, rh, seed=20 + scene_idx)
    fg = _make_foreground_scene(rw, rh, scene_idx)

    # Estrellas fijas con fase de parpadeo
    rng = random.Random(100 + scene_idx)
    stars: List[Tuple[int, int, int, float]] = [
        (rng.randint(10, rw - 10), rng.randint(10, int(rh * 0.45)), rng.randint(1, 3), rng.uniform(0, 6.28))
        for _ in range(55)
    ]

    total_frames = max(1, int(round(duration * fps)))
    ffmpeg_bin = get_ffmpeg_binary()

    cmd = [
        ffmpeg_bin,
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{rw}x{rh}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(fps),
        "-i",
        "-",
        "-vf",
        f"scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}:flags=lanczos,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
        "-an",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None

    horizon_y = int(rh * 0.41)
    for f in range(total_frames):
        t = f / float(fps)
        progress = f / float(max(1, total_frames - 1))

        frame = sky.copy()
        draw = ImageDraw.Draw(frame)

        # Estrellas parpadeando
        for sx, sy, sr, phase in stars:
            alpha = int(110 + 135 * (0.5 + 0.5 * math.sin(2.4 * t + phase)))
            draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(255, 245, 220, alpha))

        # Nubes moviéndose lentamente en paralaje
        cloud_shift = int((f * 1.1) % rw)
        cloud_crop = clouds.crop((cloud_shift, 0, cloud_shift + rw, rh))
        frame = Image.alpha_composite(frame, cloud_crop)

        # Haz de luz dorado pulsante en el horizonte (sello visual del Reel de referencia)
        glow_layer = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow_layer)
        pulse = 0.85 + 0.15 * math.sin(2.5 * t)
        beam_h = int(14 * pulse)
        gdraw.rectangle((0, horizon_y - beam_h, rw, horizon_y + beam_h), fill=(255, 236, 195, int(115 * pulse)))
        star_r = int(42 * pulse)
        gdraw.ellipse((rw // 2 - star_r * 2, horizon_y - star_r // 2, rw // 2 + star_r * 2, horizon_y + star_r // 2), fill=(255, 248, 225, 220))
        glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=10))
        frame = Image.alpha_composite(frame, glow_layer)

        # Ciudad con ligero desplazamiento vertical/escala
        city_dy = int(progress * 8)
        frame.alpha_composite(city, (0, city_dy))

        # Siluetas en primer plano con zoom sutil de cámara
        zoom = 1.0 + 0.06 * progress
        zw, zh = int(rw * zoom), int(rh * zoom)
        fg_zoomed = fg.resize((zw, zh), Image.Resampling.BILINEAR)
        crop_x = (zw - rw) // 2
        crop_y = (zh - rh) // 2
        frame = Image.alpha_composite(frame, fg_zoomed.crop((crop_x, crop_y, crop_x + rw, crop_y + rh)))

        proc.stdin.write(frame.convert("RGB").tobytes())

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg falló al renderizar motion graphics en escena {scene_idx}")
    return out_mp4
