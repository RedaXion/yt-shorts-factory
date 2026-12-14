from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
ASSETS_DIR = BASE_DIR / "assets"
MUSIC_DIR = ASSETS_DIR / "music"
CREDENTIALS_DIR = BASE_DIR / "credentials"

for _d in (DATA_DIR, OUTPUT_DIR, ASSETS_DIR, MUSIC_DIR, CREDENTIALS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


# Géneros permitidos y su estilo visual mixto según investigación de viralidad
GENRE_CONFIG = {
    "humor": {
        "label": "Humor",
        "visual_family": "3d",
        "style_prompt": (
            "High-budget modern Pixar Disney 3D animated film still, warm golden lighting, "
            "ultra-expressive cartoon character design, rich textures, vivid colorful world, "
            "vertical 9:16 portrait framing, no text, no watermark"
        ),
        "voice": "es-MX-DaliaNeural",
        "voice_rate": "+12%",
        "subtitle_accent": "&H0000D7FF",
        "hashtags": ["#Shorts", "#Humor", "#HistoriaCorta", "#Animacion3D", "#Comedia"],
    },
    "alegria": {
        "label": "Alegría",
        "visual_family": "anime_ghibli",
        "style_prompt": (
            "Luminous 2D Japanese anime film still in Studio Ghibli and Makoto Shinkai style, "
            "crisp hand-drawn ink lineart, rich watercolor painted skies, golden sunlight bokeh, "
            "warm nostalgic joyful palette, expressive eyes, vertical 9:16 framing, no text, no watermark"
        ),
        "voice": "es-MX-DaliaNeural",
        "voice_rate": "+10%",
        "subtitle_accent": "&H0033E5FF",
        "hashtags": ["#Shorts", "#Alegria", "#HistoriasPositivas", "#Anime", "#Inspiracion"],
    },
    "esperanza": {
        "label": "Esperanza",
        "visual_family": "anime_ghibli",
        "style_prompt": (
            "Luminous 2D Japanese anime film still in Studio Ghibli and Makoto Shinkai style, "
            "crisp hand-drawn ink lineart, rich watercolor painted skies, golden sunlight bokeh, "
            "warm nostalgic uplifting palette, expressive eyes, vertical 9:16 framing, no text, no watermark"
        ),
        "voice": "es-ES-ElviraNeural",
        "voice_rate": "+8%",
        "subtitle_accent": "&H0066F0FF",
        "hashtags": ["#Shorts", "#Esperanza", "#Reflexion", "#Anime", "#Motivacion"],
    },
    "misterio": {
        "label": "Misterio",
        "visual_family": "anime_ghibli",
        "style_prompt": (
            "Luminous 2D Japanese anime film still in Studio Ghibli and Makoto Shinkai style, "
            "crisp hand-drawn ink lineart, deep twilight indigo sky with warm glowing amber lantern light, "
            "painterly watercolor clouds, intriguing cozy mystery atmosphere, expressive eyes, "
            "vertical 9:16 framing, no text, no watermark"
        ),
        "voice": "es-MX-JorgeNeural",
        "voice_rate": "+11%",
        "subtitle_accent": "&H0000D7FF",
        "hashtags": ["#Shorts", "#Misterio", "#HistoriaDeMisterio", "#Anime", "#Suspenso"],
    },
    "suspenso": {
        "label": "Suspenso",
        "visual_family": "anime_ghibli",
        "style_prompt": (
            "Luminous 2D Japanese anime film still in Studio Ghibli and Makoto Shinkai style, "
            "crisp hand-drawn ink lineart, dramatic sunset and twilight rim lighting, "
            "intriguing detective adventure mood, family-friendly PG animation, expressive eyes, "
            "vertical 9:16 framing, no text, no watermark"
        ),
        "voice": "es-ES-AlvaroNeural",
        "voice_rate": "+11%",
        "subtitle_accent": "&H0000D7FF",
        "hashtags": ["#Shorts", "#Suspenso", "#Historia", "#Intriga", "#Anime"],
    },
}

CAPTION_STYLES = {
    "karaoke_gold": {
        "label": "Karaoke Dorado (Viral)",
        "accent": "&H0000D7FF",
        "primary": "&H00FFFFFF",
        "outline": "&H00000000",
        "fontsize": 88,
        "margin_v": 460,
    },
    "neon_cyan": {
        "label": "Neón Cian (Misterio)",
        "accent": "&H00FFD24C",
        "primary": "&H00FFFFFF",
        "outline": "&H00120800",
        "fontsize": 86,
        "margin_v": 460,
    },
    "bold_impact": {
        "label": "Impacto Rojo/Blanco",
        "accent": "&H003B4BFF",
        "primary": "&H00FFFFFF",
        "outline": "&H00000000",
        "fontsize": 92,
        "margin_v": 460,
    },
}

ALLOWED_GENRES = list(GENRE_CONFIG.keys())

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30
TARGET_MIN_SECONDS = 45
TARGET_MAX_SECONDS = 58


@dataclass
class Settings:
    story_provider: str = os.getenv("STORY_PROVIDER", "pollinations").lower()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    image_provider: str = os.getenv("IMAGE_PROVIDER", "cloudflare").lower()
    cloudflare_account_id: str = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
    cloudflare_api_token: str = os.getenv("CLOUDFLARE_API_TOKEN", "")
    pollinations_api_key: str = os.getenv("POLLINATIONS_API_KEY", "")
    hf_token: str = os.getenv("HF_TOKEN", "")
    tts_provider: str = os.getenv("TTS_PROVIDER", "edge_tts").lower()
    elevenlabs_api_key: str = os.getenv("ELEVENLABS_API_KEY", "")
    elevenlabs_voice_id: str = os.getenv("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB")
    caption_style: str = os.getenv("CAPTION_STYLE", "karaoke_gold").lower()
    channel_language: str = os.getenv("CHANNEL_LANGUAGE", "es").lower()
    timezone_offset_hours: int = int(os.getenv("TIMEZONE_OFFSET_HOURS", "-3"))
    daily_publish_hour: int = int(os.getenv("DAILY_PUBLISH_HOUR", "18"))
    daily_publish_minute: int = int(os.getenv("DAILY_PUBLISH_MINUTE", "0"))
    parts_gap_hours: int = int(os.getenv("PARTS_GAP_HOURS", "24"))
    youtube_client_secrets: Path = BASE_DIR / os.getenv("YOUTUBE_CLIENT_SECRETS", "credentials/client_secret.json")
    youtube_token_file: Path = BASE_DIR / os.getenv("YOUTUBE_TOKEN_FILE", "credentials/youtube_token.json")
    youtube_category_id: str = os.getenv("YOUTUBE_DEFAULT_CATEGORY_ID", "24")


def get_ffmpeg_binary() -> str:
    """Devuelve ffmpeg del sistema o el binario incluido en imageio-ffmpeg."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise RuntimeError(
            "No se encontró FFmpeg. Instala 'imageio-ffmpeg' (pip install -r requirements.txt) o FFmpeg del sistema."
        ) from exc
