#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys

from src.config import ALLOWED_GENRES, Settings
from src.database import FactoryDB
from src.email_reporter import send_email_report
from src.ideas_bank import generate_500_ideas, pop_next_unused_idea
from src.pipeline import produce_series
from src.viral_curator import curate_and_publish_best
from src.youtube_uploader import get_youtube_service, upload_pending_episodes


def main() -> int:
    parser = argparse.ArgumentParser(
        description="YT Shorts Factory — Generador y programador automático de YouTube Shorts con IA ($0)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # Comando: generate
    p_gen = sub.add_parser("generate", help="Genera una nueva serie (2-3 partes) en formato MP4 9:16")
    p_gen.add_argument("--genre", choices=ALLOWED_GENRES, default=None, help="Género de la historia")
    p_gen.add_argument("--parts", type=int, choices=[1, 2, 3], default=None, help="Número de partes (2 o 3 recomendado)")
    p_gen.add_argument("--topic", type=str, default=None, help="Tema o idea opcional para la historia")
    p_gen.add_argument("--only-part", type=int, default=None, help="Renderizar solo una parte específica (ej. 1 para prueba rápida)")
    p_gen.add_argument("--offline", action="store_true", help="Forzar modo 100% offline para pruebas locales sin red")

    # Comando: upload
    p_up = sub.add_parser("upload", help="Sube y programa en YouTube todos los Shorts renderizados pendientes")
    p_up.add_argument("--dry-run", action="store_true", help="Muestra las fechas programadas sin subir a YouTube")

    # Comando: run-auto
    p_auto = sub.add_parser("run-auto", help="Ciclo completo automático: genera una serie y la programa en YouTube")
    p_auto.add_argument("--genre", choices=ALLOWED_GENRES, default=None)
    p_auto.add_argument("--parts", type=int, choices=[2, 3], default=None)
    p_auto.add_argument("--dry-run", action="store_true", help="Genera los videos y simula la subida programada")

    # Comando: status
    sub.add_parser("status", help="Muestra el historial de series y episodios generados/programados")

    # Comando: seed-ideas
    sub.add_parser("seed-ideas", help="Genera la base de datos de 500 ideas únicas sin repetición")

    # Comando: produce-hourly
    p_hr = sub.add_parser("produce-hourly", help="Produce N videos candidatos por hora desde la base de 500 ideas")
    p_hr.add_argument("--count", type=int, default=2, help="Cantidad de videos a producir (por defecto: 2)")
    p_hr.add_argument("--offline", action="store_true")

    # Comando: curate
    p_cur = sub.add_parser("curate", help="Agente Curador Viral: evalúa candidatos y sube el mejor a YouTube")
    p_cur.add_argument("--top", type=int, default=1, help="Cuántos ganadores subir en esta ventana de 3h")
    p_cur.add_argument("--dry-run", action="store_true")

    # Comando: report
    p_rep = sub.add_parser("report", help="Agente de Reportes: envía correo con vistas, rendimiento y tendencias")
    p_rep.add_argument("--dry-run", action="store_true")

    # Comando: auth-youtube
    sub.add_parser("auth-youtube", help="Autoriza tu canal de YouTube y genera credentials/youtube_token.json sin subir videos")

    # Comando: cloud-cycle (produce N candidatos + curador viral selecciona y sube el mejor en el mismo runner)
    p_cc = sub.add_parser("cloud-cycle", help="Ciclo autónomo completo: produce candidatos, cura el más viral y lo sube a YouTube")
    p_cc.add_argument("--candidates", type=int, default=4, help="Cantidad de candidatos a generar antes de curar")
    p_cc.add_argument("--top", type=int, default=1, help="Cantidad de ganadores a subir a YouTube")
    p_cc.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()
    settings = Settings()
    db = FactoryDB()

    if args.command == "generate":
        if args.offline:
            settings.story_provider = "demo"
            settings.image_provider = "local_card"
            settings.tts_provider = "offline"
        results = produce_series(
            settings=settings,
            db=db,
            genre=args.genre,
            num_parts=args.parts,
            topic_hint=args.topic,
            only_part=args.only_part,
        )
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0

    if args.command == "upload":
        results = upload_pending_episodes(db=db, settings=settings, dry_run=args.dry_run)
        if not results:
            print("No hay episodios pendientes por subir.")
        else:
            print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0

    if args.command == "run-auto":
        produced = produce_series(settings=settings, db=db, genre=args.genre, num_parts=args.parts)
        uploaded = upload_pending_episodes(db=db, settings=settings, dry_run=args.dry_run)
        print(json.dumps({"produced": produced, "scheduled": uploaded}, ensure_ascii=False, indent=2))
        return 0

    if args.command == "status":
        rows = db.list_all_episodes()
        if not rows:
            print("Aún no hay episodios registrados.")
        else:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0

    if args.command == "seed-ideas":
        ideas = generate_500_ideas()
        print(f"Base de datos creada con {len(ideas)} ideas únicas en data/ideas_500.json")
        return 0

    if args.command == "produce-hourly":
        if args.offline:
            settings.story_provider = "demo"
            settings.image_provider = "local_card"
            settings.tts_provider = "offline"
        all_produced = []
        for _ in range(args.count):
            idea = pop_next_unused_idea()
            res = produce_series(
                settings=settings,
                db=db,
                genre=idea["genre"],
                num_parts=idea["parts"],
                topic_hint=idea["topic"],
                only_part=1,
            )
            all_produced.append({"idea_id": idea["id"], "style": idea["style_system"], "rendered": res})
        print(json.dumps(all_produced, ensure_ascii=False, indent=2))
        return 0

    if args.command == "curate":
        res = curate_and_publish_best(db=db, settings=settings, top_k=args.top, dry_run=args.dry_run)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "report":
        res = send_email_report(db=db, settings=settings, dry_run=args.dry_run)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "auth-youtube":
        get_youtube_service(settings)
        print(f"¡Canal autorizado! Token guardado en: {settings.youtube_token_file}")
        return 0

    if args.command == "cloud-cycle":
        produced = []
        for _ in range(args.candidates):
            idea = pop_next_unused_idea()
            res = produce_series(
                settings=settings,
                db=db,
                genre=idea["genre"],
                num_parts=idea["parts"],
                topic_hint=idea["topic"],
                only_part=1,
            )
            produced.append({"idea_id": idea["id"], "style": idea["style_system"], "rendered": res})
        curated = curate_and_publish_best(db=db, settings=settings, top_k=args.top, dry_run=args.dry_run)
        print(json.dumps({"produced": produced, "curated": curated}, ensure_ascii=False, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
