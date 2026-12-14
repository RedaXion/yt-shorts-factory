# Despliegue 100% Automático en la Nube (GitHub Actions 24/7)

Este proyecto está listo para correr **sin tu computador encendido** usando **GitHub Actions**:

1. **Base de 500 ideas únicas** (`data/ideas_500.json`): rota automáticamente entre tus 3 estilos ganadores (**50% Anime Ghibli**, **25% 3D Pixar**, **25% Minimalista Siluetas**) y los 5 géneros seguros sin repetir ideas.
2. **Producción horaria** (`.github/workflows/produce_2_per_hour.yml`): genera **2 Shorts candidatos por hora** todos los días.
3. **Agente Curador Viral** (`.github/workflows/curate_and_upload_3h.yml`): cada **3 horas** evalúa los candidatos, puntúa gancho/intriga/cliffhanger (0–100), selecciona el ganador más viral y lo sube automáticamente a YouTube.
4. **Agente de Reportes por Correo** (`.github/workflows/daily_email_report.yml`): todos los días consulta las vistas reales en YouTube Data API y te envía el resumen HTML con vistas, likes, top videos y género en tendencia.

## Pasos para activarlo en GitHub (5 minutos)
1. Sube esta carpeta a un repositorio en GitHub (en repositorios **públicos** GitHub Actions tiene minutos ilimitados; en privados incluye 2,000 min/mes gratis).
2. Ve a **Settings → Secrets and variables → Actions** y agrega estos secretos:
   - `GEMINI_API_KEY`: clave gratuita de [aistudio.google.com/apikey](https://aistudio.google.com/apikey) (guiones infinitos de alta intriga + curador viral).
   - `HF_TOKEN`: token gratuito de [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens) (imágenes FLUX rápidas ~3s/escena).
   - `YOUTUBE_CLIENT_SECRET_JSON`: contenido de tu `credentials/client_secret.json` de Google Cloud.
   - `YOUTUBE_TOKEN_JSON`: contenido de `credentials/youtube_token.json` (generado la primera vez que corres `python main.py upload` en tu Mac).
   - `SMTP_USER`: tu correo Gmail.
   - `SMTP_PASSWORD`: tu **Contraseña de Aplicación** de Google (en Cuenta de Google → Seguridad → Contraseñas de aplicaciones).
   - `REPORT_EMAIL_TO`: correo donde quieres recibir el reporte diario.

> **Nota de cuota de YouTube API:** La cuota gratuita estándar de YouTube Data API v3 permite **~6 subidas por día** (1,600 unidades por video de 10,000 diarias), lo que encaja perfecto con publicar el mejor video cada 3–4 horas.
