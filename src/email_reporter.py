"""Agente de Reportes por Correo — Consulta métricas de YouTube y envía reporte de rendimiento y tendencias."""
from __future__ import annotations

import os
import smtplib
from collections import defaultdict
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, Dict, List

from src.config import OUTPUT_DIR, Settings
from src.database import FactoryDB
from src.ideas_bank import load_ideas
from src.youtube_uploader import get_youtube_service


def fetch_youtube_video_stats(video_ids: List[str], settings: Settings) -> Dict[str, Dict[str, int]]:
    """Consulta vistas, likes y comentarios reales vía YouTube Data API v3."""
    if not video_ids:
        return {}
    try:
        youtube = get_youtube_service(settings)
        stats: Dict[str, Dict[str, int]] = {}
        for i in range(0, len(video_ids), 50):
            batch = video_ids[i : i + 50]
            resp = youtube.videos().list(part="statistics", id=",".join(batch)).execute()
            for item in resp.get("items", []):
                s = item.get("statistics", {})
                stats[item["id"]] = {
                    "views": int(s.get("viewCount", 0)),
                    "likes": int(s.get("likeCount", 0)),
                    "comments": int(s.get("commentCount", 0)),
                }
        return stats
    except Exception:
        return {}


def build_report_data(db: FactoryDB, settings: Settings) -> Dict[str, Any]:
    uploaded = db.list_uploaded_episodes()
    all_eps = db.list_all_episodes()
    ideas = load_ideas()
    remaining_ideas = sum(1 for i in ideas if not i.get("used"))

    video_ids = [e["youtube_video_id"] for e in uploaded if e.get("youtube_video_id")]
    yt_stats = fetch_youtube_video_stats(video_ids, settings)

    total_views = 0
    total_likes = 0
    genre_views: Dict[str, int] = defaultdict(int)
    video_rows: List[Dict[str, Any]] = []

    for ep in uploaded:
        vid = ep["youtube_video_id"]
        st = yt_stats.get(vid, {"views": 0, "likes": 0, "comments": 0})
        total_views += st["views"]
        total_likes += st["likes"]
        genre_views[ep["genre"]] += st["views"]
        video_rows.append(
            {
                "title": ep["title"],
                "genre": ep["genre"],
                "views": st["views"],
                "likes": st["likes"],
                "comments": st["comments"],
                "viral_score": ep.get("viral_score") or 0,
                "url": f"https://youtube.com/shorts/{vid}",
            }
        )

    video_rows.sort(key=lambda x: x["views"], reverse=True)
    trending_genre = max(genre_views.items(), key=lambda x: x[1])[0] if genre_views else "esperanza / misterio (Anime Ghibli)"

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "total_episodes_produced": len(all_eps),
        "total_uploaded": len(uploaded),
        "total_views": total_views,
        "total_likes": total_likes,
        "trending_genre": trending_genre,
        "remaining_ideas_in_bank": remaining_ideas,
        "top_videos": video_rows[:10],
    }


def render_html_report(data: Dict[str, Any]) -> str:
    rows_html = ""
    for v in data["top_videos"]:
        rows_html += (
            f"<tr><td><a href='{v['url']}'>{v['title']}</a></td>"
            f"<td>{v['genre']}</td><td><b>{v['views']:,}</b></td>"
            f"<td>{v['likes']:,}</td><td>{v['viral_score']}/100</td></tr>"
        )
    if not rows_html:
        rows_html = "<tr><td colspan='5'>Aún no hay videos subidos a YouTube (conecta tus credenciales OAuth).</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="es">
<body style="font-family: -apple-system, Arial, sans-serif; background:#0f172a; color:#f8fafc; padding:24px;">
  <div style="max-width:680px; margin:0 auto; background:#1e293b; border-radius:12px; padding:24px; border:1px solid #334155;">
    <h2 style="margin-top:0; color:#fbbf24;">📊 Reporte Diario — YT Shorts Factory</h2>
    <p style="color:#94a3b8;">Fecha: {data['generated_at']}</p>
    <div style="display:flex; gap:12px; flex-wrap:wrap; margin:16px 0;">
      <div style="background:#0f172a; padding:12px 16px; border-radius:8px; flex:1;">
        <div style="font-size:12px; color:#94a3b8;">Vistas Totales</div>
        <div style="font-size:24px; font-weight:bold; color:#38bdf8;">{data['total_views']:,}</div>
      </div>
      <div style="background:#0f172a; padding:12px 16px; border-radius:8px; flex:1;">
        <div style="font-size:12px; color:#94a3b8;">Videos Subidos</div>
        <div style="font-size:24px; font-weight:bold; color:#4ade80;">{data['total_uploaded']}</div>
      </div>
      <div style="background:#0f172a; padding:12px 16px; border-radius:8px; flex:1;">
        <div style="font-size:12px; color:#94a3b8;">Ideas Disponibles</div>
        <div style="font-size:24px; font-weight:bold; color:#fbbf24;">{data['remaining_ideas_in_bank']} / 500</div>
      </div>
    </div>
    <p>🔥 <b>Tendencia del canal:</b> el género con mejor tracción actual es <b>{data['trending_genre']}</b>.</p>
    <h3 style="color:#e2e8f0;">Top Shorts Publicados</h3>
    <table style="width:100%; border-collapse:collapse; font-size:13px;" border="1" cellpadding="8" bordercolor="#334155">
      <tr style="background:#0f172a;"><th>Video</th><th>Género</th><th>Vistas</th><th>Likes</th><th>Score Viral</th></tr>
      {rows_html}
    </table>
  </div>
</body>
</html>"""


def send_email_report(db: FactoryDB, settings: Settings, dry_run: bool = False) -> Dict[str, Any]:
    data = build_report_data(db, settings)
    html = render_html_report(data)

    reports_dir = OUTPUT_DIR / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / "latest_report.html"
    report_path.write_text(html, encoding="utf-8")

    if dry_run:
        return {"status": "dry_run", "report_html": str(report_path), "summary": data}

    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASSWORD", "")
    to_email = os.getenv("REPORT_EMAIL_TO", smtp_user)

    if not smtp_user or not smtp_pass or not to_email:
        raise RuntimeError(
            "Faltan SMTP_USER, SMTP_PASSWORD o REPORT_EMAIL_TO en .env / GitHub Secrets."
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"📊 YT Shorts Reporte: {data['total_views']:,} vistas | Tendencia: {data['trending_genre']}"
    msg["From"] = smtp_user
    msg["To"] = to_email
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.sendmail(smtp_user, [to_email], msg.as_string())

    return {"status": "sent", "to": to_email, "report_html": str(report_path), "summary": data}
