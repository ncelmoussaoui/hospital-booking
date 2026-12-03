# Docker-Image fürs Backend (Schritt 11).
#
# Zwei Stufen ("multi-stage build"):
#   1. builder: Pakete mit uv installieren (braucht Werkzeuge, die später nicht mehr nötig sind)
#   2. final:   nur Python + fertige Pakete + unser Code -> kleineres, sichereres Image
#
# Bauen und starten: siehe docker-compose.yml (docker compose --profile app up -d --build)

# ---------- Stufe 1: Pakete installieren ----------
FROM python:3.14-slim AS builder

# uv aus dem offiziellen Image holen (gleiche Version wie lokal)
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

# Erst NUR die Paketlisten kopieren und installieren. Docker merkt sich diesen
# Schritt ("Layer-Cache"): Ändert sich nur unser Code, muss nicht alles neu
# installiert werden -> der nächste Build geht viel schneller.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Dann unseren Code
COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app


# ---------- Stufe 2: das eigentliche Image ----------
FROM python:3.14-slim

# Nicht als "root" laufen: Wird die App gehackt, hat der Angreifer
# im Container nur die Rechte dieses einfachen Benutzers.
RUN useradd --create-home --uid 1000 appuser

WORKDIR /app
COPY --from=builder --chown=appuser:appuser /app /app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PORT=8000

USER appuser
EXPOSE 8000

# Docker fragt alle 30 Sekunden: Lebt die App noch? (nutzt unseren /health-Endpunkt)
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen(f'http://localhost:{os.environ[\"PORT\"]}/health', timeout=4)"]

# Beim Start: erst die Datenbank auf den neuesten Stand bringen, dann den Server starten.
# PORT: Hoster wie Render/Railway (Schritt 12) geben den Port so vor.
# exec: uvicorn ersetzt die Shell -> bekommt "Stopp"-Signale direkt und fährt sauber herunter.
# --proxy-headers / --forwarded-allow-ips (Schritt 12): Beim Hoster steht ein "Proxy" vor
# der App, der HTTPS entgegennimmt. So erfährt die App, dass der Besucher HTTPS benutzt.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
