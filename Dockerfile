# Volleyball Strategy Advisor - production container image.
# The core runtime is stdlib-only; the image installs optional extras for full
# functionality (YAML config, LLM router, test/hypothesis) and runs as a non-root
# user.
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    VOLLEYBALL_ENVIRONMENT=production

# Create a non-root user.
RUN groupadd --system volleyball && useradd --system --gid volleyball --create-home volleyball

WORKDIR /app

# Install the project with optional extras (no hard runtime deps).
COPY pyproject.toml README.md ./
COPY config/ ./config/
COPY hooks/ ./hooks/
COPY references/ ./references/
COPY tools/ ./tools/
COPY scripts/ ./scripts/
COPY assets/ ./assets/
COPY tests/ ./tests/
COPY __main__.py ./

RUN python -m pip install --upgrade pip && \
    python -m pip install -e ".[all]" && \
    python -m pip uninstall -y pytest hypothesis || true

USER volleyball

# Smoke-test the runtime at build time so a broken image never ships.
RUN python scripts/setup.py

ENTRYPOINT ["python", "scripts/run.py"]
CMD ["--help"]