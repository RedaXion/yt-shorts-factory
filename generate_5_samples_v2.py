#!/usr/bin/env python3
"""Genera 5 muestras nuevas completas (42-50s, alta intriga, 10 escenas c/u) usando Cloudflare FLUX + Edge-TTS."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from bakeoff_5_systems import assemble_custom_ref_video
from src.audio_generator import generate_episode_audio
from src.config import OUTPUT_DIR, Settings, get_ffmpeg_binary
from src.story_generator import EpisodeScript, SceneBeat
from src.video_editor import _render_scene_clip, assemble_short_video
from src.visual_generator import _generate_cloudflare_image

SAMPLES_DIR = OUTPUT_DIR / "samples_v2"

STYLE_PROMPTS = {
    "ghibli": (
        "Luminous 2D Japanese anime film still in Studio Ghibli and Makoto Shinkai style, "
        "crisp hand-drawn ink outlines, rich watercolor lighting, expressive eyes, warm atmospheric bokeh, "
        "vertical 9:16 portrait composition, no text, no watermark"
    ),
    "pixar": (
        "High-budget modern Pixar Disney 3D animated movie still, vibrant expressive cartoon characters, "
        "rich cinematic lighting, smooth detailed 3D textures, playful colorful world, "
        "vertical 9:16 portrait composition, no text, no watermark"
    ),
    "minimalista": (
        "Minimalist 2D digital paper-cutout illustration on deep midnight navy-indigo starry sky background, "
        "flat dark-navy faceless silhouettes outlined with glowing warm golden-cream rim light, "
        "luminous drifting clouds and radiant horizon light beams, clean dark sky top third, "
        "vertical 9:16 composition, no text, no watermark"
    ),
}

SAMPLES = [
    {
        "id": "m1_ghibli_puerta_lluvia",
        "name": "Muestra 1 — Anime Ghibli (Misterio): La puerta número 13 que solo aparece con lluvia",
        "style": "ghibli",
        "genre": "misterio",
        "voice": "es-MX-JorgeNeural",
        "subtitle_mode": "karaoke_gold",
        "char_sheet": "Sofía, a curious 21-year-old student with short bob dark hair, clear raincoat over a red scarf, carrying a transparent umbrella",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="La puerta número 13 que solo aparece cuando llueve (Parte 1/2)",
            hook="Sofía pasaba frente a ese callejón todos los días, pero la puerta número trece solo existía bajo la lluvia.",
            description="Misterio estilo Anime Ghibli. Mira la Parte 2 en el perfil.",
            hashtags=["#Shorts", "#Misterio", "#Anime"],
            scenes=[
                SceneBeat(1, "Sofía cruzaba ese callejón todos los días, pero esa puerta azul jamás había estado ahí.", "Sofía under a transparent umbrella staring amazed at an ornate glowing blue wooden door appearing in a rain-slicked brick alley at twilight", "zoom_in", "pulse"),
                SceneBeat(2, "Al día siguiente volvió con sol brillante... y solo encontró una pared de ladrillo vacía.", "Sofía standing in front of a plain sunlit brick wall with zero doors, looking deeply puzzled in bright daylight", "pan_right", "whoosh"),
                SceneBeat(3, "Pensó que lo había imaginado, hasta que una semana después volvió a llover fuerte.", "Heavy sparkling raindrops falling on cobblestone street as Sofía runs with her transparent umbrella toward the glowing alley", "zoom_out", "whoosh"),
                SceneBeat(4, "Allí estaba otra vez: madera azul, manija de bronce y una luz tibia saliendo por debajo.", "Close-up of the magical blue door with brass doorknob and warm golden light glowing under the threshold in rain", "zoom_in", "chime"),
                SceneBeat(5, "Respiró hondo, giró el picaporte y entró a una biblioteca silenciosa que olía a lluvia y café.", "Sofía stepping inside a breathtaking cozy towering wooden library filled with floating warm lanterns and tall bookshelves", "zoom_out", "chime"),
                SceneBeat(6, "No había nadie atendiendo, solo un escritorio con un libro abierto exactamente en la fecha de hoy.", "An antique wooden desk bathed in warm lamp light with a single leather-bound book lying open", "pan_left", "whoosh"),
                SceneBeat(7, "Pero al acercarse, Sofía sintió un escalofrío de asombro: la página tenía su propia letra.", "Close-up of Sofía's shocked wide eyes looking down at glowing handwritten calligraphy in the open book", "zoom_in", "pulse"),
                SceneBeat(8, "Describía el examen que casi reprueba esa mañana... y el nombre de la persona que iba a ayudar mañana.", "Magical close-up of glowing golden ink writing itself across cream paper pages in soft lantern light", "pan_right", "chime"),
                SceneBeat(9, "Justo cuando iba a pasar a la siguiente hoja, la lluvia afuera empezó a detenerse.", "Tall arched library windows showing rain clouds clearing into moonlight while the doorway begins to shimmer softly", "zoom_out", "whoosh"),
                SceneBeat(10, "Escuchó pasos bajando la escalera de madera. ¿Quién era el guardián de la puerta? Mira la Parte 2 en el perfil.", "Sofía turning sharply toward a glowing wooden spiral staircase with a warm silhouette descending from above", "zoom_in", "pulse"),
            ],
        ),
    },
    {
        "id": "m2_ghibli_piano_plaza",
        "name": "Muestra 2 — Anime Ghibli (Esperanza + Intriga): El piano que sonaba solo de noche",
        "style": "ghibli",
        "genre": "esperanza",
        "voice": "es-ES-ElviraNeural",
        "subtitle_mode": "karaoke_gold",
        "char_sheet": "Lucas, a gentle 23-year-old street violinist with tousled brown hair, olive green coat, carrying a wooden violin case",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="El piano abandonado que tocaba una melodía imposible (Parte 1/2)",
            hook="Todos decían que el piano viejo de la plaza no funcionaba, hasta que Lucas lo escuchó sonar.",
            description="Historia emotiva con misterio estilo Ghibli.",
            hashtags=["#Shorts", "#Esperanza", "#Anime"],
            scenes=[
                SceneBeat(1, "En el centro de la plaza había un piano viejo con las teclas trabadas que nadie tocaba hacía años.", "An antique wooden upright piano sitting beneath golden streetlights and autumn trees in a quiet evening town square", "zoom_in", "chime"),
                SceneBeat(2, "Pero cada vez que Lucas pasaba triste después del trabajo, escuchaba una sola nota suave.", "Lucas walking past the square in his olive coat holding his violin case, stopping in surprise as golden musical notes shimmer in the air", "pan_right", "whoosh"),
                SceneBeat(3, "Se acercó convencido de que era el viento... pero el aire estaba completamente quieto.", "Close-up of Lucas looking intently at the silent piano keys under warm amber lantern light, calm starry evening", "zoom_out", "pulse"),
                SceneBeat(4, "Levantó la tapa con cuidado y encontró una partitura doblada que nadie había visto antes.", "Close-up of Lucas's hands discovering a neatly folded vintage sheet music page tucked inside the wooden piano lid", "zoom_in", "chime"),
                SceneBeat(5, "Tenía una dedicatoria escrita a lápiz: para quien crea que su música ya no importa.", "Warm close-up of handwritten pencil notes on cream sheet music illuminated by golden sunset glow", "pan_left", "whoosh"),
                SceneBeat(6, "Curioso, Lucas presionó la primera tecla... y contra toda lógica, sonó limpia y cristalina.", "Lucas gently pressing a piano key as warm golden light particles rise into the twilight sky", "zoom_in", "chime"),
                SceneBeat(7, "Empezó a tocar la melodía desconocida y, uno por uno, los vecinos abrieron sus ventanas.", "Warmly lit apartment windows around the cozy European plaza opening as smiling neighbors listen to the twilight music", "zoom_out", "whoosh"),
                SceneBeat(8, "A mitad de la canción, una anciana elegante se detuvo frente al piano con lágrimas de alegría.", "A kind elderly woman in a warm shawl standing near the piano smiling emotionally with glistening eyes", "pan_right", "chime"),
                SceneBeat(9, "Le dijo en voz baja: esa canción la compuso mi esposo hace cuarenta años y nunca la publicó.", "Close-up of the elderly woman speaking warmly to astonished Lucas beside the glowing piano", "zoom_in", "pulse"),
                SceneBeat(10, "Pero cuando Lucas miró la firma en la hoja, vio una fecha de ayer. ¿Quién la dejó ahí? Parte 2 en el perfil.", "Dramatic close-up of Lucas staring in awe at the bottom of the sheet music under golden streetlamp light", "zoom_out", "pulse"),
            ],
        ),
    },
    {
        "id": "m3_ghibli_brujula_perdida",
        "name": "Muestra 3 — Anime Ghibli (Suspenso suave): La brújula que no apunta al norte",
        "style": "ghibli",
        "genre": "suspenso",
        "voice": "es-CO-GonzaloNeural",
        "subtitle_mode": "neon_cyan",
        "char_sheet": "Nora, a sharp 20-year-old map restorer with dark hair in a ponytail, round glasses, beige trench coat and leather satchel",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="Encontró una brújula que no apunta al norte... apunta a secretos (Parte 1/2)",
            hook="Nora heredó una brújula antigua que jamás apuntaba al norte, hasta que decidió seguirla.",
            description="Suspenso inteligente estilo Ghibli.",
            hashtags=["#Shorts", "#Suspenso", "#Misterio"],
            scenes=[
                SceneBeat(1, "Nora heredó una brújula de latón de su abuelo, pero su aguja giraba hacia cualquier lado menos el norte.", "Close-up of Nora holding an intricate glowing brass compass with a bright cyan needle spinning softly in her palm", "zoom_in", "pulse"),
                SceneBeat(2, "Un martes cualquiera, la aguja se clavó con fuerza apuntando directo hacia una estación vieja.", "Nora in her beige trench coat standing on a breezy sunset hill holding the compass pointing firmly toward a distant clocktower station", "pan_right", "whoosh"),
                SceneBeat(3, "Intrigada, decidió seguirla cruzando tres barrios mientras la aguja vibraba cada vez más rápido.", "Dynamic shot of Nora walking briskly through picturesque lantern-lit streets following the glowing cyan compass needle", "zoom_out", "whoosh"),
                SceneBeat(4, "Se detuvo frente a un casillero olvidado de objetos perdidos que llevaba cerrado veinte años.", "Nora standing before a row of vintage brass train station lockers bathed in dramatic twilight rays", "zoom_in", "chime"),
                SceneBeat(5, "El encargado le dijo que nadie había reclamado ese casillero... pero el número coincidía con su fecha de nacimiento.", "Friendly elderly station keeper pointing in surprise at locker number 14 while Nora checks her compass", "pan_left", "pop"),
                SceneBeat(6, "Cuando abrieron la puerta, adentro había una caja metálica sellada con una llave exactamente igual a la suya.", "Close-up of a weathered antique blue metal box resting inside the locker with a gleaming keyhole", "zoom_in", "chime"),
                SceneBeat(7, "Al abrirla, encontró un mapa antiguo de la ciudad con cinco puntos marcados en tinta dorada.", "Nora carefully unrolling a detailed antique city map glowing with five delicate golden compass points", "zoom_out", "whoosh"),
                SceneBeat(8, "El primer punto era la estación donde estaba parada... y el segundo ya estaba parpadeando suavemente.", "Extreme close-up of the map as the second golden mark shimmers with gentle magical cyan light", "zoom_in", "pulse"),
                SceneBeat(9, "Detrás del mapa había una nota de su abuelo: si la brújula despertó, el tiempo ya empezó a correr.", "Nora reading a handwritten parchment note with focused determined eyes under warm station lights", "pan_right", "whoosh"),
                SceneBeat(10, "En ese instante, la aguja apuntó directo a un desconocido que la observaba desde la puerta. Mira la Parte 2 en el perfil.", "Nora glancing up sharply as a mysterious coat-clad traveler stands silhouetted in the sunlit station archway", "zoom_in", "pulse"),
            ],
        ),
    },
    {
        "id": "m4_3d_pixar_robot_cocina",
        "name": "Muestra 4 — 3D Pixar (Humor + Giro): El robot demasiado literal que se hizo viral",
        "style": "pixar",
        "genre": "humor",
        "voice": "es-MX-DaliaNeural",
        "subtitle_mode": "karaoke_gold",
        "char_sheet": "Bip, a cute chubby white-and-teal retro kitchen robot with big glowing expressive digital eyes, tiny chef apron and shiny round antenna",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="Compró un robot de cocina demasiado literal y causó un caos adorable (Parte 1/2)",
            hook="Leo compró un robot barato para ayudar en su cafetería, pero Bip tomaba cada frase al pie de la letra.",
            description="Comedia 3D estilo Pixar. Parte 2 en el perfil.",
            hashtags=["#Shorts", "#Humor", "#Animacion3D"],
            scenes=[
                SceneBeat(1, "Leo compró un robot de segunda mano llamado Bip para salvar su pequeña cafetería.", "Bip the cute chubby white-and-teal retro robot wearing a tiny chef apron saluting proudly inside a cozy sunlit cafe", "zoom_in", "pop"),
                SceneBeat(2, "El único problema es que Bip interpretaba cada instrucción de manera cien por ciento literal.", "Close-up of Bip's adorable big glowing teal digital eyes blinking eagerly while holding a shiny whisk", "pan_right", "whoosh"),
                SceneBeat(3, "Cuando Leo dijo: rompe el hielo con los clientes, Bip trajo un martillo gigante de juguete y cubos de hielo.", "Hilarious 3D scene of Bip proudly smashing giant ice cubes on the cafe counter with a foam toy hammer while customers laugh", "zoom_out", "pop"),
                SceneBeat(4, "Leo se agarró la cabeza, pero los clientes no paraban de reír y grabar todo con sus celulares.", "A young barista smiling in comedic disbelief while cheerful cafe guests film Bip happily on their phones", "pan_left", "whoosh"),
                SceneBeat(5, "Al mediodía, Leo le pidió: ponle mucho corazón a ese pastel de chocolate.", "Bip concentrating hilariously hard in a bright kitchen surrounded by chocolate frosting and sprinkles", "zoom_in", "pop"),
                SceneBeat(6, "Bip construyó una torre gigante de treinta corazones de crema que casi tocaba el techo.", "A towering comical masterpiece chocolate cake stacked high with cute pink cream hearts glowing in warm cafe light", "zoom_out", "chime"),
                SceneBeat(7, "En dos horas, el video de Bip tenía medio millón de vistas y una fila enorme afuera del local.", "A joyful sunny city sidewalk packed with smiling people lining up outside the colorful cozy cafe", "pan_right", "whoosh"),
                SceneBeat(8, "Pero esa tarde entró el dueño de la cadena más famosa de cafeterías con cara muy seria.", "A tall dramatic business executive in a sharp suit stepping through the cafe door while Bip waves enthusiastically", "zoom_in", "pulse"),
                SceneBeat(9, "Pidió un café que lo dejara sin palabras... y Bip activó su modo secreto de ingeniero.", "Close-up of Bip's digital eyes turning into sparkling golden stars as tiny steam puffs rise from his antenna", "zoom_out", "chime"),
                SceneBeat(10, "Lo que Bip sirvió en esa taza cambió el futuro de la cafetería para siempre. Mira la Parte 2 en el perfil.", "Bip presenting a glowing covered silver cloche on a tray toward the amazed executive in dramatic golden lighting", "zoom_in", "pulse"),
            ],
        ),
    },
    {
        "id": "m5_minimalista_faro_martes",
        "name": "Muestra 5 — Minimalista Siluetas (Estilo Reel Ref): El faro apagado que brilla los martes",
        "style": "minimalista",
        "genre": "misterio",
        "voice": "es-AR-TomasNeural",
        "subtitle_mode": "ref_minimal",
        "char_sheet": "A lone dark-navy silhouette of a coastal keeper in a long coat outlined with crisp warm golden rim light",
        "episode": EpisodeScript(
            part_number=1, total_parts=2,
            title="El faro desconectado hace 30 años que se enciende cada martes (Parte 1/2)",
            hook="Nadie vive en el viejo faro de la costa desde hace treinta años, pero cada martes su luz despierta.",
            description="Misterio minimalista estilo siluetas doradas.",
            hashtags=["#Shorts", "#Misterio", "#Suspenso"],
            scenes=[
                SceneBeat(1, "El viejo faro del acantilado lleva treinta años sin electricidad ni caminos para subir.", "Minimalist dark-navy silhouette of a tall coastal lighthouse on a rocky cliff outlined in warm golden rim light under a starry indigo sky", "zoom_in", "pulse"),
                SceneBeat(2, "Sin embargo, cada martes exactamente a las dos de la madrugada, su haz dorado cruza el mar.", "A radiant golden beam of light bursting from the lighthouse tower across luminous midnight clouds and calm dark ocean", "pan_right", "whoosh"),
                SceneBeat(3, "Los pescadores del pueblo miran desde el puerto en silencio, porque esa luz jamás falla.", "A row of minimalist dark-navy rim-lit silhouettes of villagers standing on a coastal pier gazing up at the glowing beam", "zoom_out", "chime"),
                SceneBeat(4, "Un joven ingeniero decidió escalar el sendero rocoso un martes por la noche para descubrir el secreto.", "Lone golden rim-lit traveler silhouette climbing a winding cliffside path toward the towering glowing lighthouse", "pan_left", "whoosh"),
                SceneBeat(5, "Al llegar a la puerta oxidada, notó que el candado estaba intacto y cubierto de sal marina.", "Close-up minimalist silhouette of a glowing golden antique padlock on a tall dark doorway surrounded by drifting mist", "zoom_in", "pulse"),
                SceneBeat(6, "Pero al mirar hacia arriba, escuchó el suave zumbido de engranajes antiguos girando solos.", "Silhouetted glowing golden clockwork gears floating softly behind the arched lantern room glass in starry clouds", "zoom_out", "chime"),
                SceneBeat(7, "De pronto, el haz de luz dejó de girar... y apuntó directamente hacia un punto fijo en el horizonte.", "Dramatic wide minimalist shot of the lighthouse beam locking straight onto a distant glowing star on the dark sea horizon", "pan_right", "whoosh"),
                SceneBeat(8, "Sobre las olas tranquilas apareció la silueta luminosa de un barco antiguo pidiendo guía.", "Minimalist glowing cream silhouette of a graceful classic sailing ship emerging gently from luminous midnight mist", "zoom_in", "chime"),
                SceneBeat(9, "Pero cuando miró el reloj de su muñeca, las agujas marcaban el año mil novecientos noventa y seis.", "Minimalist glowing golden clock dial suspended in deep navy starry clouds with radiant cream light rays", "zoom_out", "pulse"),
                SceneBeat(10, "Entonces la puerta del faro se abrió sola desde adentro. ¿Quién encendía la luz? Mira la Parte 2 en el perfil.", "Tall glowing golden doorway opening in the base of the lighthouse illuminating the lone silhouette standing in awe", "zoom_in", "pulse"),
            ],
        ),
    },
]


def main() -> None:
    settings = Settings()
    settings.tts_provider = "edge_tts"
    results: List[Dict[str, str]] = []

    for item in SAMPLES:
        sid = item["id"]
        work_dir = SAMPLES_DIR / sid
        img_dir = work_dir / "images"
        img_dir.mkdir(parents=True, exist_ok=True)
        ep: EpisodeScript = item["episode"]
        final_mp4 = SAMPLES_DIR / f"{sid}.mp4"

        print(f"\n=== Generando {item['name']} ===", flush=True)
        ep_audio = generate_episode_audio(
            genre=item["genre"],
            episode=ep,
            work_dir=work_dir,
            settings=settings,
            voice_override=item["voice"],
        )
        print(f"   -> Voz OK: {ep_audio.total_duration:.1f}s ({len(ep_audio.all_words)} palabras)", flush=True)

        style_prefix = STYLE_PROMPTS[item["style"]]
        img_paths: List[Path] = []
        for sc in ep.scenes:
            out_img = img_dir / f"scene_{sc.scene_number:02d}.png"
            if not (out_img.exists() and out_img.stat().st_size > 20000):
                full_prompt = f"{style_prefix}. Scene: {sc.visual_prompt}. Consistent character: {item['char_sheet']}."
                ok = _generate_cloudflare_image(
                    full_prompt,
                    out_img,
                    settings.cloudflare_account_id,
                    settings.cloudflare_api_token,
                    steps=6,
                )
                if not ok:
                    raise RuntimeError(f"Error generando escena {sc.scene_number} de {sid} en Cloudflare FLUX")
                print(f"   -> Escena {sc.scene_number}/{len(ep.scenes)} generada (Cloudflare FLUX)", flush=True)
            img_paths.append(out_img)

        if item["subtitle_mode"] == "ref_minimal":
            ffmpeg_bin = get_ffmpeg_binary()
            clips_dir = work_dir / "clips"
            clips_dir.mkdir(parents=True, exist_ok=True)
            clip_paths = []
            for sc, ip, sc_a in zip(ep.scenes, img_paths, ep_audio.scene_audios):
                cp = clips_dir / f"clip_{sc.scene_number:02d}.mp4"
                _render_scene_clip(ip, sc_a.duration, sc.camera, cp, ffmpeg_bin)
                clip_paths.append(cp)
            assemble_custom_ref_video(item["genre"], clip_paths, ep, ep_audio, work_dir, final_mp4)
        else:
            assemble_short_video(
                genre=item["genre"],
                episode=ep,
                image_paths=img_paths,
                episode_audio=ep_audio,
                work_dir=work_dir,
                final_output_path=final_mp4,
                caption_style=item["subtitle_mode"],
            )

        print(f"   -> LISTO: {final_mp4} ({ep_audio.total_duration:.1f}s)", flush=True)
        results.append({"id": sid, "name": item["name"], "duration": f"{ep_audio.total_duration:.1f}s", "video_path": str(final_mp4)})

    print("\n=== 5 MUESTRAS V2 COMPLETADAS ===")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
