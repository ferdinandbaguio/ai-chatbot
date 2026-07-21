# ── Base image ────────────────────────────────────────────────────────────────
FROM python:3.12-slim

# ── System hardening ──────────────────────────────────────────────────────────
# Run as non-root user — if the app is exploited, attacker has no root access
RUN adduser --disabled-password --gecos "" appuser

WORKDIR /app

# ── Dependencies (cached layer) ───────────────────────────────────────────────
# Copy dependency files first so Docker reuses this layer when only code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Application code ──────────────────────────────────────────────────────────
COPY . .

# Hand ownership to non-root user before switching
RUN chown -R appuser:appuser /app
USER appuser

# ── Runtime ───────────────────────────────────────────────────────────────────
EXPOSE 8000

# Health check — Docker (and cloud platforms) will restart unhealthy containers
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

# GROQ_API_KEY must be injected at runtime via --env-file, never baked in
# .chroma/ must be mounted at runtime via -v, never baked in
# Example: docker run --env-file .env -v $(pwd)/.chroma:/app/.chroma:ro -p 8000:8000 orion-assistant
# Worker count is controlled by WEB_CONCURRENCY env var (set in docker-compose.yml)
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

