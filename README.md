# YT Shorts Factory — Sistema Automatizado de Shorts con IA ($0)

Pipeline modular en Python que crea, edita y programa automáticamente **YouTube Shorts serializados (2–3 partes)** en español, optimizados para retención y cumplimiento de las políticas de monetización de YouTube.

## Características
- **Estilo visual mixto por género:**
  - *Humor, Alegría, Esperanza* → Animación **3D cinematográfica** (estilo Pixar moderno).
  - *Misterio, Suspenso* → Ilustración **2D cinematográfica** (estilo Ghibli / novela gráfica).
- **Consistencia de personajes:** Usa una hoja de personaje (*Character Sheet*) fija en todas las escenas y partes de cada serie.
- **Filtro estricto de seguridad (doble capa):** Bloquea automáticamente *sexualidad, groserías, terror, alcohol, drogas, política y religión*.
- **Edición automática 9:16 con FFmpeg:** Movimiento 2.5D (*Ken Burns*), subtítulos cinéticos resaltando la palabra activa en zona segura, voz neuronal en español (`edge-tts`), cama musical libre de derechos por género y efectos de sonido (SFX) sincronizados en cada cambio de escena.
- **Subida programada a YouTube:** Programa automáticamente Parte 1, Parte 2 y Parte 3 espaciadas por horario usando YouTube Data API v3 (`publishAt`).

---

## Instalación rápida

```bash
cd /Users/christopherrodriguez/.gemini/antigravity/scratch/yt-shorts-factory
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

---

## Uso

### 1. Generar una serie de prueba ($0 sin API keys)
```bash
# Genera la Parte 1 de una historia de misterio (modo online gratuito: Pollinations + Edge-TTS)
python main.py generate --genre misterio --only-part 1

# Genera una serie completa (2 o 3 partes)
python main.py generate --genre humor --parts 2

# Prueba 100% offline (sin internet)
python main.py generate --genre misterio --only-part 1 --offline
```

### 2. Activar guiones infinitos gratuitos (Gemini o Groq)
Edita `.env` y agrega una clave gratuita de [Google AI Studio](https://aistudio.google.com/apikey) o [Groq](https://console.groq.com/keys):
```env
STORY_PROVIDER=gemini
GEMINI_API_KEY=tu_clave_gratuita
```

### 3. Configurar subida automática programada a YouTube
1. Ve a [Google Cloud Console](https://console.cloud.google.com/), crea un proyecto y habilita **YouTube Data API v3**.
2. Crea credenciales **OAuth 2.0 (Aplicación de escritorio)** y descarga el JSON como `credentials/client_secret.json`.
3. Simula primero el calendario de publicación:
   ```bash
   python main.py upload --dry-run
   ```
4. Sube y programa los Shorts pendientes (la primera vez abrirá el navegador para autorizar tu canal):
   ```bash
   python main.py upload
   ```

### 4. Automatización diaria (cron en macOS/Linux)
Para generar y programar una serie nueva automáticamente cada 2 días a las 09:00:
```cron
0 9 */2 * * cd /Users/christopherrodriguez/.gemini/antigravity/scratch/yt-shorts-factory && .venv/bin/python main.py run-auto >> data/cron.log 2>&1
```

## Música propia (opcional)
Puedes colocar pistas `.mp3` o `.wav` libres de derechos en `assets/music/<genero>/` (por ejemplo `assets/music/misterio/`) y el sistema las usará automáticamente en lugar de la cama musical generada por código.
