"""Base de datos de 500 ideas únicas con alto potencial viral y 100% libres de tópicos prohibidos."""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config import DATA_DIR
from src.safety import validate_text_safety

IDEAS_FILE = DATA_DIR / "ideas_500.json"

# Distribución según preferencia del usuario:
# 50% Estilo 3 (Anime Ghibli/Shinkai), 25% Estilo 2 (3D Pixar), 25% Estilo 1 (Minimalista Siluetas)
STYLE_WEIGHTS = [
    ("s3_anime_ghibli", 50),
    ("s2_3d_pixar", 25),
    ("s1_minimalista", 25),
]

PROTAGONISTS_BY_GENRE = {
    "misterio": [
        "un relojero nocturno", "una bibliotecaria curiosa", "un guardia de museo",
        "un estudiante de arquitectura", "una restauradora de mapas antiguos",
        "un cartero de un pueblo costero", "un joven fotógrafo", "una violinista viajera",
        "un mecánico de trenes antiguos", "una coleccionista de llaves",
    ],
    "suspenso": [
        "una técnica de torres de control", "un operador de cámaras nocturno",
        "un repartidor de último turno", "una ingeniera de faros", "un investigador de objetos perdidos",
        "una periodista escolar", "un piloto de drones de rescate", "una traductora de diarios viejos",
        "un guía de túneles históricos", "un archivista de una estación central",
    ],
    "esperanza": [
        "una ilustradora principiante", "un panadero jubilado", "un niño con un cuaderno azul",
        "una florista de esquina", "un músico callejero", "una maestra de pueblo",
        "un carpintero silencioso", "una astrónoma aficionada", "un corredor lesionado",
        "una costurera de teatro",
    ],
    "alegria": [
        "un perro callejero súper astuto", "un abuelo inventor", "una pastelera creativa",
        "un grupo de vecinos de un edificio viejo", "un niño que repara bicicletas",
        "una bibliotecaria con un loro hablador", "un conductor de autobús musical",
        "una abuela gamer", "un jardinero de azoteas", "una niña coleccionista de semillas",
    ],
    "humor": [
        "un gato naranja que se cree gerente", "un robot doméstico demasiado literal",
        "un mapache experto en abrir mochilas", "un chef perfeccionista con un asistente torpe",
        "un loro que imita alarmas del barrio", "un mago principiante al que todo le sale al revés",
        "un perro que aprendió a pedir comida por micrófono", "un repartidor con el GPS más terco",
        "un pingüino curioso en una estación científica", "un inventor de cafeteras exageradas",
    ],
}

CATALYSTS_BY_GENRE = {
    "misterio": [
        "descubre una puerta numerada que solo aparece cuando llueve",
        "encuentra un reloj que atrasa exactamente un minuto y salva personas",
        "recibe una carta fechada diez años en el futuro con su letra",
        "nota que un cuadro del pasillo cambia un detalle cada medianoche",
        "escucha una melodía que solo suena en un andén abandonado",
        "halla un boleto de tren antiguo que aún marca la hora exacta de hoy",
        "descubre un libro en la estantería cuyas páginas se escriben solas",
        "encuentra una brújula que no apunta al norte sino a objetos perdidos",
        "ve una luz dorada encenderse cada martes en un faro desconectado",
        "abre una caja musical que muestra un mapa escondido en el techo",
    ],
    "suspenso": [
        "detecta una señal imposible en el radar de una sala completamente vacía",
        "encuentra una maleta olvidada con tres llaves y un cronómetro detenido",
        "descubre un mensaje cifrado escondido en los boletos del metro",
        "nota que el ascensor del edificio se detiene en un piso que no existe en los planos",
        "recibe una llamada desde una cabina telefónica que lleva años desconectada",
        "ve en la cámara cuatro cómo un autómata antiguo se mueve solo una vez al año",
        "descubre un compartimento secreto detrás del reloj central de la estación",
        "halla un cuaderno de pistas que describe exactamente su ruta de regreso a casa",
        "escucha un código morse suave saliendo de las tuberías de la biblioteca",
        "encuentra una fotografía antigua del lugar donde aparece alguien idéntico a él",
    ],
    "esperanza": [
        "deja una nota anónima en un banco del parque y desata una cadena de gestos",
        "empieza a regalar dibujos en las servilletas de un café y cambia la vida de un desconocido",
        "repara un piano abandonado en la plaza y reúne a todo el barrio",
        "planta flores en grietas de una calle gris hasta transformar toda la cuadra",
        "deja libros envueltos con pistas amables en el transporte público",
        "ayuda a una desconocida a recuperar un objeto valioso justo antes de un viaje",
        "crea un buzón secreto de deseos cumplidos entre vecinos que nunca se hablaban",
        "enseña un truco sencillo a un niño tímido que termina ganando un concurso",
        "construye un pequeño refugio de lluvia en la parada del autobús",
        "guarda durante años un mensaje de ánimo que regresa a sus manos cuando más lo necesita",
    ],
    "alegria": [
        "organiza sin querer la fiesta sorpresa más grande del vecindario",
        "convierte una tarde de apagón en el mejor cine al aire libre del año",
        "reúne a dos viejos amigos gracias a una coincidencia increíble en el mercado",
        "descubre que su pequeño talento oculto hace reír a toda una estación de tren",
        "logra que un vecino gruñón se convierta en el mayor fan de sus recetas",
        "improvisa un concierto improvisado bajo la lluvia que se vuelve viral en el barrio",
        "crea un torneo amistoso de aviones de papel desde los balcones",
        "resuelve un malentendido enorme con el regalo más creativo posible",
        "arma una búsqueda del tesoro para los niños del edificio en un día lluvioso",
        "transforma un error de cocina en el postre favorito de toda la ciudad",
    ],
    "humor": [
        "decide tomar el control del negocio familiar justo el día de la inspección",
        "intenta impresionar a un crítico famoso y todo sale hilarantemente bien por accidente",
        "confunde las instrucciones y construye la máquina más absurda pero útil del mundo",
        "se hace pasar por estatua decorativa para evitar que lo descubran",
        "compite contra la inteligencia artificial del edificio en un duelo ridículo",
        "organiza un plan maestro de tres pasos solo para conseguir una galleta",
        "traduce todo de forma demasiado literal y provoca el caos más divertido en la oficina",
        "intenta guardar un secreto sencillo pero sus gestos lo delatan en segundos",
        "abre una escuela secreta de modales para mascotas del vecindario",
        "confunde un concurso de cocina con una feria de ciencias y gana el primer premio",
    ],
}

TWIST_HOOKS = [
    "pero nadie esperaba lo que había escrito en el reverso",
    "hasta que descubrió que el mensaje llevaba su propio apellido",
    "pero faltaban solo sesenta segundos para que desapareciera para siempre",
    "sin imaginar que alguien más llevaba veinte años buscándolo",
    "y la verdadera razón detrás de todo te va a dejar sin palabras",
]


def _pick_style(idx: int) -> str:
    # 70% s3_anime_ghibli (favorito del usuario), 15% s2_3d_pixar, 15% s1_minimalista
    mod = idx % 20
    if mod < 14:
        return "s3_anime_ghibli"
    if mod < 17:
        return "s2_3d_pixar"
    return "s1_minimalista"


def generate_500_ideas(out_path: Path = IDEAS_FILE) -> List[Dict[str, Any]]:
    """Genera y guarda exactamente 500 ideas únicas, variadas y 100% validadas."""
    ideas: List[Dict[str, Any]] = []
    genres = ["misterio", "suspenso", "esperanza", "alegria", "humor"]
    idx = 1

    # 5 géneros × 10 protagonistas × 10 catalizadores = 500 combinaciones únicas exactas
    for g_idx, genre in enumerate(genres):
        protags = PROTAGONISTS_BY_GENRE[genre]
        catalysts = CATALYSTS_BY_GENRE[genre]
        for p_idx, protag in enumerate(protags):
            for c_idx, cat in enumerate(catalysts):
                twist = TWIST_HOOKS[(idx + p_idx + c_idx) % len(TWIST_HOOKS)]
                topic = f"{protag.capitalize()} {cat}, {twist}."
                safety = validate_text_safety(topic)
                if not safety.is_safe:
                    raise ValueError(f"Idea insegura en banco: {topic} -> {safety.violations}")

                style = _pick_style(idx)
                # Si es misterio/suspenso, favorecer Anime Ghibli y Minimalista; si es humor/alegría, favorecer 3D Pixar y Ghibli
                if genre in ("humor", "alegria") and style == "s1_minimalista":
                    style = "s2_3d_pixar"
                elif genre in ("misterio", "suspenso") and style == "s2_3d_pixar":
                    style = "s1_minimalista"

                ideas.append(
                    {
                        "id": idx,
                        "genre": genre,
                        "style_system": style,
                        "parts": 2 if idx % 3 != 0 else 3,
                        "topic": topic,
                        "used": False,
                    }
                )
                idx += 1

    # Mezclar orden de forma reproducible para variedad semanal real
    rng = random.Random(202612)
    rng.shuffle(ideas)
    for new_id, item in enumerate(ideas, start=1):
        item["id"] = new_id

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ideas, ensure_ascii=False, indent=2), encoding="utf-8")
    return ideas


def load_ideas(path: Path = IDEAS_FILE) -> List[Dict[str, Any]]:
    if not path.exists():
        return generate_500_ideas(path)
    return json.loads(path.read_text(encoding="utf-8"))


def pop_next_unused_idea(
    path: Path = IDEAS_FILE, preferred_style: Optional[str] = None
) -> Dict[str, Any]:
    ideas = load_ideas(path)
    candidates = [i for i in ideas if not i.get("used")]
    if not candidates:
        # Si se completaron las 500 ideas, reinicia el ciclo
        for i in ideas:
            i["used"] = False
        candidates = ideas

    chosen = None
    if preferred_style:
        matching = [i for i in candidates if i.get("style_system") == preferred_style]
        if matching:
            chosen = matching[0]
    if not chosen:
        chosen = candidates[0]

    chosen["used"] = True
    path.write_text(json.dumps(ideas, ensure_ascii=False, indent=2), encoding="utf-8")
    return chosen
