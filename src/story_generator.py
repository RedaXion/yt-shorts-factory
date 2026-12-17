from __future__ import annotations

import json
import random
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import requests

from src.config import ALLOWED_GENRES, GENRE_CONFIG, Settings
from src.safety import FORBIDDEN_TOPICS_PROMPT_RULE, validate_texts_safety


@dataclass
class SceneBeat:
    scene_number: int
    narration: str
    visual_prompt: str
    camera: str = "zoom_in"
    sfx: str = "whoosh"


@dataclass
class EpisodeScript:
    part_number: int
    total_parts: int
    title: str
    hook: str
    description: str
    hashtags: List[str]
    scenes: List[SceneBeat]

    @property
    def full_narration(self) -> str:
        return " ".join(s.narration.strip() for s in self.scenes if s.narration.strip())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "part_number": self.part_number,
            "total_parts": self.total_parts,
            "title": self.title,
            "hook": self.hook,
            "description": self.description,
            "hashtags": self.hashtags,
            "scenes": [
                {
                    "scene_number": s.scene_number,
                    "narration": s.narration,
                    "visual_prompt": s.visual_prompt,
                    "camera": s.camera,
                    "sfx": s.sfx,
                }
                for s in self.scenes
            ],
        }


@dataclass
class StorySeries:
    slug: str
    title: str
    genre: str
    total_parts: int
    character_sheet: str
    episodes: List[EpisodeScript] = field(default_factory=list)


# Banco inicial de historias serializadas (100% libres de tópicos prohibidos)
# Permite probar todo el pipeline en $0 sin necesidad de API keys.
DEMO_SERIES_BANK: List[Dict[str, Any]] = [
    {
        "slug": "el-reloj-que-atrasa-un-minuto",
        "title": "El reloj que atrasaba un minuto",
        "genre": "misterio",
        "total_parts": 2,
        "character_sheet": (
            "Mateo, a curious 19-year-old student with messy dark brown hair, round brass glasses, "
            "a cozy navy blue corduroy jacket and a satchel, expressive bright eyes"
        ),
        "episodes": [
            {
                "part_number": 1,
                "title": "Encontró un reloj que atrasaba un minuto... y le salvó el día (Parte 1/2)",
                "hook": "Mateo compró un reloj viejo que siempre atrasaba exactamente un minuto, hasta que descubrió por qué.",
                "description": (
                    "Mateo compra un antiguo reloj de bolsillo en un mercado de pulgas. "
                    "Al principio parece descompuesto, pero ese minuto de diferencia esconde un secreto increíble. "
                    "¡Entra al perfil para ver la Parte 2!"
                ),
                "scenes": [
                    {
                        "narration": "Mateo compró un reloj antiguo en un mercado.",
                        "visual_prompt": "Close-up of Mateo holding a glowing antique golden pocket watch in a cozy sunlit flea market",
                        "camera": "zoom_in",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Pero siempre atrasaba exactamente un minuto.",
                        "visual_prompt": "Macro close-up of the ornate brass pocket watch hands ticking backwards slightly, warm amber sparkle",
                        "camera": "zoom_out",
                        "sfx": "pop",
                    },
                    {
                        "narration": "El anciano relojero le advirtió con una sonrisa:",
                        "visual_prompt": "Medium shot of a kind elderly watchmaker with silver beard smiling warmly behind a wooden counter of antique clocks",
                        "camera": "pan_right",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Nunca lo abras antes de la medianoche.",
                        "visual_prompt": "Close-up of the elderly watchmaker's wise eyes illuminated by a warm golden desk lamp",
                        "camera": "zoom_in",
                        "sfx": "pulse",
                    },
                    {
                        "narration": "Al día siguiente, Mateo corrió hacia la estación.",
                        "visual_prompt": "Dynamic medium shot of Mateo sprinting down a charming European cobblestone street at golden dusk",
                        "camera": "pan_left",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Llegaba tarde a la entrevista más importante de su vida.",
                        "visual_prompt": "Close-up of Mateo's anxious determined face with round brass glasses as streetlights glow behind him",
                        "camera": "zoom_in",
                        "sfx": "pop",
                    },
                    {
                        "narration": "Miró el reloj: faltaba un minuto.",
                        "visual_prompt": "Over-the-shoulder shot of Mateo glancing down at the golden pocket watch in his hand",
                        "camera": "zoom_out",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Pero al llegar al andén, el tren ya había partido.",
                        "visual_prompt": "Wide cinematic shot of Mateo standing alone on a misty vintage train platform watching red tail lights fade away",
                        "camera": "pan_right",
                        "sfx": "pulse",
                    },
                    {
                        "narration": "De pronto, escuchó un suave clic metálico en su mano.",
                        "visual_prompt": "Close-up of the brass pocket watch opening slightly with bright golden magic light radiating from tiny gears",
                        "camera": "zoom_in",
                        "sfx": "chime",
                    },
                    {
                        "narration": "La manecilla retrocedió sesenta segundos de golpe.",
                        "visual_prompt": "Extreme close-up of glowing golden clock hands spinning backwards with luminous blue and gold sparks",
                        "camera": "zoom_out",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Y las hojas del suelo empezaron a flotar hacia el cielo.",
                        "visual_prompt": "Medium shot of amazed Mateo looking up as glowing golden autumn leaves float upwards around him in twilight",
                        "camera": "pan_left",
                        "sfx": "chime",
                    },
                    {
                        "narration": "En un parpadeo, el tren estaba de vuelta frente a él.",
                        "visual_prompt": "Grand vertical shot of a warmly lit vintage train stopped right beside Mateo with open doors and golden light",
                        "camera": "zoom_in",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Al subir, vio un sobre dorado con su nombre en el asiento.",
                        "visual_prompt": "Close-up of a cream envelope with a glowing golden wax seal resting on a velvet train seat",
                        "camera": "zoom_out",
                        "sfx": "pulse",
                    },
                    {
                        "narration": "¿Quién sabía el secreto del reloj? Mira la Parte 2 en el perfil.",
                        "visual_prompt": "Dramatic close-up of Mateo's surprised face reflected in the train window with glowing city lights outside",
                        "camera": "zoom_in",
                        "sfx": "chime",
                    },
                ],
            },
            {
                "part_number": 2,
                "title": "La nota secreta del reloj que retrocede el tiempo (Parte 2/2)",
                "hook": "Mateo abrió la nota en el tren y descubrió que no era el único dueño del reloj.",
                "description": (
                    "Segunda y última parte de 'El reloj que atrasaba un minuto'. "
                    "¿Quién dejó la nota en el asiento del tren? ¡Suscríbete para más historias de misterio!"
                ),
                "scenes": [
                    {
                        "narration": "Mateo abrió la nota con manos temblorosas mientras el tren avanzaba entre las luces de la ciudad.",
                        "visual_prompt": "Mateo sitting by a train window opening a cream parchment letter, city bokeh lights glowing outside in evening blue",
                        "camera": "zoom_in",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Decía una sola frase: usa tu minuto extra en la estación central, alguien olvidará algo valioso.",
                        "visual_prompt": "Close-up of elegant handwritten calligraphy on warm paper illuminated by a cozy train reading lamp",
                        "camera": "pan_left",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Confundido, bajó en la estación central y observó el reloj gigante del vestíbulo.",
                        "visual_prompt": "Mateo standing in a grand sunlit railway hall with soaring glass arches and a giant ornate clock overhead",
                        "camera": "zoom_out",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "A pocos pasos, una niña pequeña dejó caer su cuaderno de dibujos sobre un banco sin darse cuenta.",
                        "visual_prompt": "A cheerful young girl with a yellow backpack walking away while a colorful sketchbook rests forgotten on a wooden bench",
                        "camera": "pan_right",
                        "sfx": "pop",
                    },
                    {
                        "narration": "Mateo corrió, recogió el cuaderno y se lo entregó justo antes de que cerraran las puertas de su autobús.",
                        "visual_prompt": "Mateo happily handing the sketchbook back to the smiling young girl and her grateful mother beside a bright city bus",
                        "camera": "zoom_in",
                        "sfx": "chime",
                    },
                    {
                        "narration": "En ese instante, el reloj en su bolsillo dio un pequeño sonido y se ajustó a la hora exacta.",
                        "visual_prompt": "Close-up of the golden pocket watch hands clicking precisely into alignment with a soft warm sparkle",
                        "camera": "zoom_in",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Al levantar la vista, vio al anciano vendedor del mercado saludándolo con el sombrero desde el otro lado de la plaza.",
                        "visual_prompt": "The kind elderly watchmaker tipping his hat with a knowing smile across a lively golden-hour plaza",
                        "camera": "pan_left",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "El reloj no estaba hecho para cambiar el pasado, sino para regalar pequeños milagros a tiempo. ¿A quién ayudarías tú con un minuto extra?",
                        "visual_prompt": "Mateo smiling warmly while walking into a glowing golden sunset street, holding the pocket watch close, inspiring cinematic vista",
                        "camera": "zoom_out",
                        "sfx": "chime",
                    },
                ],
            },
        ],
    },
    {
        "slug": "el-gato-que-dirigia-una-panaderia",
        "title": "El gato que salvó la panadería del barrio",
        "genre": "humor",
        "total_parts": 2,
        "character_sheet": (
            "Bigotes, a chubby orange tabby cat wearing a tiny crooked white chef hat and a red bowtie, "
            "big expressive emerald eyes, very proud posture"
        ),
        "episodes": [
            {
                "part_number": 1,
                "title": "El gato que se creía chef y revolucionó el barrio (Parte 1/2)",
                "hook": "Nadie compraba en la panadería de Don Luis... hasta que su gato decidió tomar el control de la cocina.",
                "description": (
                    "Don Luis estaba a punto de cerrar su pequeña panadería, pero Bigotes tenía un plan muy peculiar. "
                    "¡Entra al perfil para ver cómo termina en la Parte 2!"
                ),
                "scenes": [
                    {
                        "narration": "La panadería de Don Luis llevaba semanas vacía, hasta que su gato Bigotes decidió convertirse en gerente.",
                        "visual_prompt": "Bigotes the chubby orange tabby cat wearing a tiny white chef hat sitting proudly on a wooden bakery counter with fresh croissants",
                        "camera": "zoom_in",
                        "sfx": "pop",
                    },
                    {
                        "narration": "Cada mañana, Bigotes se sentaba en la vitrina mirando fijamente a los vecinos con cara de crítico culinario.",
                        "visual_prompt": "Bigotes sitting behind a sparkling bakery glass window with a hilarious serious judging expression, warm morning sunlight",
                        "camera": "pan_right",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Un día, saltó sobre la masa fresca y dejó cuatro huellitas perfectas en forma de flor sobre un pan dulce.",
                        "visual_prompt": "Bigotes playfully pressing his fluffy paws onto golden bread dough leaving adorable paw prints, flour dust floating in the air",
                        "camera": "zoom_out",
                        "sfx": "pop",
                    },
                    {
                        "narration": "Don Luis casi se desmaya, pero ya no tenía tiempo de rehacerlo, así que lo metió al horno tal cual.",
                        "visual_prompt": "A kind jolly baker with flour on his apron looking comically shocked while sliding a tray of paw-shaped buns into a warm glowing oven",
                        "camera": "pan_left",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Cuando salió dorado y crujiente, una vecina lo vio desde la calle y exclamó: ¡es el pan más tierno del mundo!",
                        "visual_prompt": "A delighted smiling woman pointing excitedly through the bakery window at golden freshly baked paw-shaped sweet rolls",
                        "camera": "zoom_in",
                        "sfx": "chime",
                    },
                    {
                        "narration": "En diez minutos se vendió toda la bandeja y la fila ya daba la vuelta a la esquina.",
                        "visual_prompt": "A cheerful bustling neighborhood sidewalk with happy neighbors lining up outside a cozy sunlit corner bakery",
                        "camera": "zoom_out",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Bigotes, sintiéndose una celebridad, caminaba saludando a todos como si fuera dueño del edificio.",
                        "visual_prompt": "Bigotes strutting proudly down the bakery counter wearing his red bowtie while smiling customers take photos with phones",
                        "camera": "pan_right",
                        "sfx": "pop",
                    },
                    {
                        "narration": "Pero al día siguiente llegó el inspector de cocina más estricto de la ciudad. ¿Qué hizo Bigotes? Mira la Parte 2 en el perfil.",
                        "visual_prompt": "A tall dramatic food critic with a clipboard entering the bakery door while Bigotes freezes wide-eyed holding a whisk",
                        "camera": "zoom_in",
                        "sfx": "pulse",
                    },
                ],
            },
            {
                "part_number": 2,
                "title": "El inspector de cocina frente al gato chef (Parte 2/2)",
                "hook": "El inspector más estricto de la ciudad entró a la panadería... y Bigotes improvisó la jugada más divertida.",
                "description": (
                    "Parte 2 de 'El gato que salvó la panadería del barrio'. "
                    "¿Logrará Don Luis pasar la inspección? ¡Suscríbete para más historias!"
                ),
                "scenes": [
                    {
                        "narration": "El inspector entró con su libreta lista para anotar cada detalle, y Don Luis se quedó helado.",
                        "visual_prompt": "The strict tall inspector adjusting his glasses with a stern look inside the cozy bakery while Don Luis smiles nervously",
                        "camera": "zoom_in",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Pero Bigotes no era ningún novato: al instante saltó detrás del mostrador y se quedó quieto como una estatua de porcelana.",
                        "visual_prompt": "Bigotes sitting completely frozen next to decorative ceramic cat figurines on a shelf, blending in hilariously with wide eyes",
                        "camera": "pan_left",
                        "sfx": "pop",
                    },
                    {
                        "narration": "El inspector revisó la cocina reluciente, probó un pan recién horneado con un sello de madera en forma de huellita... y sonrió.",
                        "visual_prompt": "The strict inspector taking a bite of a glowing golden sweet bun and instantly melting into a joyful surprised smile",
                        "camera": "zoom_in",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Dijo que era el mejor pan artesanal que había probado en veinte años y le dio la calificación máxima.",
                        "visual_prompt": "The inspector proudly stamping a sparkling golden five-star certificate on the bakery counter while Don Luis celebrates",
                        "camera": "zoom_out",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Justo al despedirse, miró hacia la repisa y susurró: qué bonita estatua de gato... aunque juro que acaba de parpadear.",
                        "visual_prompt": "Close-up of Bigotes winking playfully with one emerald eye while sitting among the ceramic cat statues",
                        "camera": "zoom_in",
                        "sfx": "pop",
                    },
                    {
                        "narration": "Desde ese día, la panadería adoptó un molde oficial con la huella de Bigotes y una zona especial en la ventana solo para él.",
                        "visual_prompt": "Cozy sunlit bakery window with a plush velvet cushion where Bigotes lounges happily beside a sign reading Panaderia Bigotes",
                        "camera": "pan_right",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Don Luis nunca volvió a preocuparse por las ventas, y Bigotes cobra su sueldo en galletas de atún puntualmente cada viernes.",
                        "visual_prompt": "Don Luis laughing warmly while serving Bigotes a tiny fancy plate of cat treats at a miniature table",
                        "camera": "zoom_out",
                        "sfx": "chime",
                    },
                ],
            },
        ],
    },
    {
        "slug": "la-carta-en-el-banco-del-parque",
        "title": "El banco de las cartas anónimas",
        "genre": "esperanza",
        "total_parts": 2,
        "character_sheet": (
            "Clara, a gentle 24-year-old illustrator with wavy chestnut hair in a loose bun, "
            "a soft mustard yellow knit sweater and a canvas tote bag, warm expressive brown eyes"
        ),
        "episodes": [
            {
                "part_number": 1,
                "title": "Dejó una nota anónima en el parque y cambió un barrio entero (Parte 1/2)",
                "hook": "Clara estaba pasando el peor lunes de su año, hasta que decidió dejar un mensaje escondido en un banco.",
                "description": (
                    "A veces una pequeña palabra amable llega justo a quien más la necesita. "
                    "Entra al perfil para descubrir quién respondió en la Parte 2."
                ),
                "scenes": [
                    {
                        "narration": "Clara llevaba semanas sintiendo que sus sueños de ser ilustradora nunca despegarían.",
                        "visual_prompt": "Clara sitting on a peaceful park bench under golden autumn trees, gently holding a closed sketchbook with a thoughtful expression",
                        "camera": "zoom_in",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Antes de irse del parque, arrancó una hoja de su cuaderno, dibujó un pequeño sol y escribió: hoy hiciste más de lo que crees.",
                        "visual_prompt": "Close-up of Clara's hand sketching a warm glowing sun and neat encouraging words on a cream notebook page",
                        "camera": "pan_right",
                        "sfx": "chime",
                    },
                    {
                        "narration": "La dobló con cuidado y la dejó bajo una piedrita pintada sobre el banco de madera.",
                        "visual_prompt": "A folded paper note tucked neatly beneath a smooth painted pebble on a sunlit wooden park bench",
                        "camera": "zoom_out",
                        "sfx": "pop",
                    },
                    {
                        "narration": "Al día siguiente regresó por pura curiosidad... y la nota ya no estaba.",
                        "visual_prompt": "Clara walking back to the park bench in soft morning light, looking surprised to see the spot empty",
                        "camera": "zoom_in",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "En su lugar había otra hoja diferente, con un dibujo sencillo de un paraguas y una frase: gracias, necesitaba leer eso antes de mi examen.",
                        "visual_prompt": "A new folded note with a charming little umbrella doodle resting under the same pebble in warm sunlight",
                        "camera": "pan_left",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Emocionada, Clara decidió dejar otro dibujo al día siguiente, y luego otro más.",
                        "visual_prompt": "Clara smiling brightly while sketching cheerful watercolor postcards at a cozy sunny cafe window",
                        "camera": "zoom_out",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "En dos semanas, el banco parecía un buzón secreto lleno de mensajes positivos de desconocidos ayudándose entre sí.",
                        "visual_prompt": "The park bench decorated with colorful tiny folded notes and cheerful neighbors smiling as they read them in golden sunlight",
                        "camera": "pan_right",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Hasta que una mañana encontró un sobre dorado dirigido especialmente a 'la artista del sol'. ¿Quién lo dejó? Mira la Parte 2 en el perfil.",
                        "visual_prompt": "A shimmering golden envelope resting on the wooden bench with glowing sunrise rays illuminating Clara's amazed face",
                        "camera": "zoom_in",
                        "sfx": "pulse",
                    },
                ],
            },
            {
                "part_number": 2,
                "title": "El sobre dorado que cambió la vida de Clara (Parte 2/2)",
                "hook": "Clara abrió el sobre dorado en el banco del parque y no podía creer lo que había adentro.",
                "description": (
                    "Final de 'El banco de las cartas anónimas'. Cuando das luz a los demás, siempre encuentra el camino de regreso."
                ),
                "scenes": [
                    {
                        "narration": "Clara abrió el sobre dorado mientras los primeros rayos del sol iluminaban los árboles del parque.",
                        "visual_prompt": "Clara gently opening a golden envelope on the park bench bathed in warm sunrise light, magical dust particles",
                        "camera": "zoom_in",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Adentro había una invitación de la editorial infantil más querida de la ciudad.",
                        "visual_prompt": "Close-up of a beautifully printed official invitation card with tiny star illustrations in Clara's hands",
                        "camera": "pan_right",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "La directora de arte había encontrado uno de sus dibujos un día difícil y reconoció su talento al instante.",
                        "visual_prompt": "A warm smiling art director in a bright creative studio holding up Clara's little sun drawing with admiration",
                        "camera": "zoom_out",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Meses después, el primer libro ilustrado de Clara salió a la venta, inspirado en las historias reales del banco del parque.",
                        "visual_prompt": "A vibrant colorful children's storybook displayed in a cozy sunlit bookstore window with a sun on the cover",
                        "camera": "zoom_in",
                        "sfx": "chime",
                    },
                    {
                        "narration": "Y cada lunes, sin importar cuánto trabajo tenga, Clara vuelve al mismo banco a dejar un nuevo dibujo.",
                        "visual_prompt": "Clara happily placing a fresh little sun drawing under the painted pebble on the wooden park bench",
                        "camera": "pan_left",
                        "sfx": "whoosh",
                    },
                    {
                        "narration": "Porque a veces, el gesto más pequeño que haces por alguien más es el mismo puente que abre tu propio camino.",
                        "visual_prompt": "Wide uplifting sunrise view over the glowing park with smiling people walking along sunlit paths, heartwarming cinematic atmosphere",
                        "camera": "zoom_out",
                        "sfx": "chime",
                    },
                ],
            },
        ],
    },
]


def _pick_genre(preferred: Optional[str], last_genre: Optional[str]) -> str:
    if preferred and preferred.lower() in ALLOWED_GENRES:
        return preferred.lower()
    candidates = [g for g in ALLOWED_GENRES if g != last_genre]
    return random.choice(candidates)


def _slugify(text: str) -> str:
    clean = re.sub(r"[^a-zA-Z0-9\s-]", "", text.lower())
    clean = re.sub(r"\s+", "-", clean).strip("-")
    return clean[:60] or f"serie-{random.randint(1000, 9999)}"


def _build_part_llm_prompt(
    genre: str,
    part_number: int,
    total_parts: int,
    topic_hint: Optional[str],
    series_title: Optional[str] = None,
    character_sheet: Optional[str] = None,
    previous_summary: Optional[str] = None,
) -> str:
    genre_label = GENRE_CONFIG[genre]["label"]
    hint_line = f"Idea/tema del usuario: {topic_hint}\n" if topic_hint else ""
    continuity = ""
    if part_number > 1 and series_title and character_sheet:
        continuity = (
            f"CONTINUACIÓN OBLIGATORIA de la serie '{series_title}'.\n"
            f"Usa EXACTAMENTE este character_sheet: {character_sheet}\n"
            f"Resumen de lo ocurrido hasta ahora: {previous_summary}\n"
        )
    ending_rule = (
        f"La última escena DEBE cerrar con un cliffhanger fuerte invitando a ver la Parte {part_number + 1} en el perfil."
        if part_number < total_parts
        else "La última escena debe cerrar la historia con un giro satisfactorio y una pregunta breve para comentarios."
    )

    return f"""Eres un guionista maestro de YouTube Shorts virales en español especializado en ALTÍSIMA INTRIGA y retención hasta el último segundo.
Escribe SOLO la Parte {part_number} de {total_parts} de una historia del género: {genre_label}.
{hint_line}{continuity}
{FORBIDDEN_TOPICS_PROMPT_RULE}

REQUISITOS DE DURACIÓN E INTRIGA (OBLIGATORIOS — DOBLE PLATAFORMA YOUTUBE SHORTS + TIKTOK REWARDS):
- Duración objetivo: 62 a 68 segundos hablados (~175 a 205 palabras en español en total) para calificar a monetización en TikTok (>1 min) y YouTube Shorts a la vez.
- Exactamente 16 escenas rápidas (10 a 14 palabras por escena, ~3.8 a 4.2 segundos cada una).
- Estructura de 3 actos con intriga creciente:
  * Escenas 1-2 (Gancho irresistible): lanza un misterio, paradoja o situación imposible desde la primera palabra (sin saludos ni intros).
  * Escenas 3-12 (Escalada y mini-giros): introduce 3 pistas inesperadas que cambian lo que el espectador creía ("Pero cuando miró de cerca...", "Lo que nadie sabía es que...").
  * Escenas 13-16 (Clímax): {ending_rule}
- `character_sheet` en INGLÉS MUY CONSISTENTE (edad, cabello, ropa fija, colores exactos).
- `visual_prompt` en INGLÉS, descriptivo y cinematográfico (15 a 24 palabras), apto para toda la familia.
- `camera`: alterna entre "zoom_in", "zoom_out", "pan_left", "pan_right".
- `sfx`: elige entre "whoosh", "chime", "pop", "pulse".

Devuelve ÚNICAMENTE un JSON válido (sin markdown):
{{
  "series_title": "Título atractivo de la serie en español",
  "character_sheet": "Detailed consistent English character appearance description",
  "part_number": {part_number},
  "title": "Título viral con intriga (Parte {part_number}/{total_parts})",
  "hook": "Frase gancho de los primeros 3 segundos",
  "description": "Descripción breve para YouTube invitando al perfil",
  "summary_for_next_part": "Resumen en 1-2 frases exactas de cómo termina esta parte para continuar sin huecos",
  "scenes": [
    {{
      "narration": "Frase atrapante en español (10-14 palabras)",
      "visual_prompt": "Detailed cinematic English visual description of this exact beat",
      "camera": "zoom_in",
      "sfx": "whoosh"
    }}
  ]
}}"""


def _extract_json(raw_text: str) -> Dict[str, Any]:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]
    return json.loads(text)


def _call_gemini(prompt: str, settings: Settings) -> Dict[str, Any]:
    if not settings.gemini_api_key:
        raise RuntimeError("Falta GEMINI_API_KEY en .env")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.9,
            "responseMimeType": "application/json",
        },
    }
    resp = requests.post(url, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return _extract_json(text)


def _call_pollinations_text(prompt: str) -> Dict[str, Any]:
    url = "https://text.pollinations.ai/openai"
    payload = {
        "model": "openai",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Eres un guionista experto en YouTube Shorts virales en español. "
                    "Responde ÚNICAMENTE con un objeto JSON válido, sin texto adicional."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.9,
        "response_format": {"type": "json_object"},
    }
    for attempt in range(4):
        resp = requests.post(url, json=payload, timeout=90)
        if resp.status_code == 200:
            text = resp.json()["choices"][0]["message"]["content"]
            return _extract_json(text)
        if resp.status_code in (402, 429):
            m = re.search(r"Retry after\s+(\d+)s", resp.text, re.IGNORECASE)
            wait_s = int(m.group(1)) + 2 if m else 16
            print(f"   (límite gratuito de Pollinations texto: esperando {wait_s}s...)", flush=True)
            time.sleep(wait_s)
            continue
        resp.raise_for_status()
    raise RuntimeError("Límite temporal de Pollinations alcanzado. Intenta de nuevo o agrega GEMINI_API_KEY gratis en .env.")


def _call_groq(prompt: str, settings: Settings) -> Dict[str, Any]:
    if not settings.groq_api_key:
        raise RuntimeError("Falta GROQ_API_KEY en .env")
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.groq_model,
        "messages": [
            {"role": "system", "content": "Responde únicamente con JSON válido."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.85,
        "response_format": {"type": "json_object"},
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=60)
    resp.raise_for_status()
    text = resp.json()["choices"][0]["message"]["content"]
    return _extract_json(text)


def _parse_series_dict(raw: Dict[str, Any], genre: str, num_parts: int) -> StorySeries:
    hashtags_base = GENRE_CONFIG[genre]["hashtags"]
    episodes: List[EpisodeScript] = []
    for idx, ep in enumerate(raw["episodes"], start=1):
        part_num = int(ep.get("part_number", idx))
        part_tag = f"#Parte{part_num}"
        hashtags = list(dict.fromkeys(hashtags_base + [part_tag]))
        scenes: List[SceneBeat] = []
        for s_idx, s in enumerate(ep["scenes"], start=1):
            scenes.append(
                SceneBeat(
                    scene_number=s_idx,
                    narration=s["narration"].strip(),
                    visual_prompt=s["visual_prompt"].strip(),
                    camera=s.get("camera", "zoom_in"),
                    sfx=s.get("sfx", "whoosh"),
                )
            )
        episodes.append(
            EpisodeScript(
                part_number=part_num,
                total_parts=num_parts,
                title=ep["title"].strip(),
                hook=ep.get("hook", scenes[0].narration).strip(),
                description=ep["description"].strip(),
                hashtags=hashtags,
                scenes=scenes,
            )
        )

    slug = raw.get("slug") or _slugify(raw["title"])
    return StorySeries(
        slug=slug,
        title=raw["title"].strip(),
        genre=genre,
        total_parts=len(episodes),
        character_sheet=raw["character_sheet"].strip(),
        episodes=episodes,
    )


def _validate_series(series: StorySeries) -> None:
    texts: List[str] = [series.title, series.character_sheet]
    for ep in series.episodes:
        texts.extend([ep.title, ep.description, ep.hook])
        for sc in ep.scenes:
            texts.extend([sc.narration, sc.visual_prompt])
    result = validate_texts_safety(texts)
    if not result.is_safe:
        raise ValueError(f"Contenido rechazado por filtro de seguridad: {result.violations}")


def generate_story_series(
    settings: Settings,
    genre: Optional[str] = None,
    num_parts: Optional[int] = None,
    topic_hint: Optional[str] = None,
    used_slugs: Optional[List[str]] = None,
    last_genre: Optional[str] = None,
) -> StorySeries:
    """Genera una serie de 2 o 3 partes validada contra tópicos prohibidos."""
    chosen_genre = _pick_genre(genre, last_genre)
    chosen_parts = num_parts if num_parts in (1, 2, 3) else random.choice([2, 3])
    used = set(used_slugs or [])

    provider = settings.story_provider
    # Si el usuario escribe un tema propio, usar siempre IA real (pollinations si está en demo)
    if topic_hint and provider == "demo":
        provider = "pollinations"

    if provider in ("pollinations", "gemini", "groq"):
        episodes_raw: List[Dict[str, Any]] = []
        series_title: Optional[str] = None
        char_sheet: Optional[str] = None
        prev_summary: Optional[str] = None

        for part_num in range(1, chosen_parts + 1):
            prompt = _build_part_llm_prompt(
                genre=chosen_genre,
                part_number=part_num,
                total_parts=chosen_parts,
                topic_hint=topic_hint,
                series_title=series_title,
                character_sheet=char_sheet,
                previous_summary=prev_summary,
            )
            last_err: Optional[Exception] = None
            part_data: Optional[Dict[str, Any]] = None
            for attempt in range(4):
                try:
                    if provider == "gemini" and attempt < 2:
                        candidate = _call_gemini(prompt, settings)
                    elif provider == "groq" and attempt < 2:
                        candidate = _call_groq(prompt, settings)
                    else:
                        # Respaldo automático a Pollinations si Gemini/Groq da 429/503 temporal
                        candidate = _call_pollinations_text(prompt)
                    if not candidate.get("scenes"):
                        raise ValueError("Respuesta sin escenas")
                    part_data = candidate
                    break
                except Exception as exc:
                    last_err = exc
                    time.sleep(3)
            if not part_data:
                raise RuntimeError(f"No se pudo generar la Parte {part_num} con {provider}: {last_err}")

            if not series_title:
                series_title = part_data.get("series_title") or part_data.get("title") or "Historia Original"
            if not char_sheet:
                char_sheet = part_data.get("character_sheet") or "A friendly expressive main character"
            prev_summary = part_data.get("summary_for_next_part") or part_data.get("description", "")
            part_data["part_number"] = part_num
            episodes_raw.append(part_data)

        raw = {
            "title": series_title,
            "character_sheet": char_sheet,
            "episodes": episodes_raw,
        }
        series = _parse_series_dict(raw, chosen_genre, chosen_parts)
        series.slug = f"{_slugify(series.title)}-{random.randint(1000, 9999)}"
        _validate_series(series)
        return series

    # Modo "demo" ($0 sin API key): selecciona del banco validado
    matching = [s for s in DEMO_SERIES_BANK if s["genre"] == chosen_genre and s["slug"] not in used]
    if not matching:
        matching = [s for s in DEMO_SERIES_BANK if s["slug"] not in used]
    if not matching:
        matching = DEMO_SERIES_BANK

    chosen = dict(random.choice(matching))
    if chosen["slug"] in used:
        chosen["slug"] = f"{chosen['slug']}-{random.randint(100, 999)}"
    series = _parse_series_dict(chosen, chosen["genre"], chosen["total_parts"])
    _validate_series(series)
    return series
