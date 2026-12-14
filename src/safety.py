from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Iterable, List


# Reglas estrictas de tópicos prohibidos definidos por el usuario:
# sexualidad, groserías, terror, alcohol, drogas, política y religión.
FORBIDDEN_TOPICS_PROMPT_RULE = (
    "REGLAS ABSOLUTAS DE CONTENIDO (CERO TOLERANCIA): "
    "Está estrictamente PROHIBIDO incluir, mencionar o insinuar: "
    "1) Sexualidad, contenido sugerente o romántico adulto. "
    "2) Groserías, insultos o lenguaje vulgar. "
    "3) Terror, miedo extremo, fantasmas malignos, sangre, gore, violencia gráfica o pesadillas. "
    "   (El misterio y suspenso deben ser tipo detective, acertijo o intriga inteligente apta para toda la familia). "
    "4) Alcohol, bares, embriaguez o bebidas alcohólicas. "
    "5) Drogas, sustancias ilícitas o adicciones. "
    "6) Política, partidos, elecciones, presidentes, ideologías o gobiernos actuales. "
    "7) Religión, iglesias, dioses, demonios, rituales o doctrinas religiosas."
)

# Lista de palabras/raíces bloqueadas por categoría (en español e inglés para prompts visuales)
FORBIDDEN_KEYWORDS = {
    "sexualidad": [
        "sexo", "sexual", "erotico", "erotica", "desnudo", "desnuda", "porno", "sensual",
        "seduccion", "lujuria", "nude", "naked", "sexy", "nsfw", "lingerie", "erotic",
    ],
    "groserias": [
        "mierda", "puta", "puto", "carajo", "joder", "cabron", "pendejo", "estupido",
        "imbecil", "maldito", "chingar", "verga", "culo", "concha", "boludo", "pelotudo",
        "fuck", "shit", "bitch", "asshole", "bastard", "damn",
    ],
    "terror": [
        "terror", "horror", "sangre", "sangriento", "gore", "cadaver", "asesinato", "asesino",
        "demonio", "poseido", "posesion", "exorcismo", "zombi", "zombie", "monstruo asesino",
        "pesadilla macabra", "mutilacion", "blood", "bloody", "corpse", "murder", "slasher",
        "creepy horror", "nightmare fuel", "jumpscare",
    ],
    "alcohol": [
        "alcohol", "cerveza", "vino", "whisky", "whiskey", "vodka", "tequila", "ron",
        "borracho", "borracha", "embriagado", "cantina", "bar de copas", "licor", "drunk",
        "beer", "wine", "liquor", "cocktail",
    ],
    "drogas": [
        "droga", "drogas", "cocaina", "marihuana", "heroina", "metanfetamina", "narcotrafico",
        "narcotico", "sobredosis", "fumar porros", "weed", "cocaine", "heroin", "meth", "drugs",
    ],
    "politica": [
        "politica", "politico", "presidente", "elecciones", "partido politico", "congreso",
        "senado", "izquierda", "derecha", "socialismo", "capitalismo", "dictadura", "gobierno",
        "diputado", "campana electoral", "politics", "politician", "election", "government",
    ],
    "religion": [
        "religion", "religioso", "iglesia", "biblia", "coran", "sacerdote", "pastor",
        "pecado", "infierno", "diablo", "satanas", "rezar", "oracion religiosa", "milagro divino",
        "church", "bible", "priest", "devil", "satan", "religious", "mosque", "temple ritual",
    ],
}


@dataclass
class SafetyResult:
    is_safe: bool
    violations: List[str]


def _normalize(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", without_accents).strip()


def validate_text_safety(text: str) -> SafetyResult:
    """Valida que un texto (guión, título o prompt visual) no contenga tópicos prohibidos."""
    normalized = _normalize(text)
    violations: List[str] = []

    for category, keywords in FORBIDDEN_KEYWORDS.items():
        for kw in keywords:
            pattern = r"\b" + re.escape(kw) + r"\b"
            if re.search(pattern, normalized):
                violations.append(f"{category}:{kw}")

    return SafetyResult(is_safe=len(violations) == 0, violations=violations)


def validate_texts_safety(texts: Iterable[str]) -> SafetyResult:
    all_violations: List[str] = []
    for t in texts:
        res = validate_text_safety(t)
        all_violations.extend(res.violations)
    unique_violations = sorted(set(all_violations))
    return SafetyResult(is_safe=len(unique_violations) == 0, violations=unique_violations)
