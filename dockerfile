# Imagen base ligera de Python.
FROM python:3.11-slim-bookworm

# uv se copia desde su imagen oficial con versión fija: ni `curl | bash` ni
# instalaciones que cambian entre builds.
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_PYTHON_DOWNLOADS=never

# Node.js 20 desde NodeSource con clave firmada (sin `curl | bash`). Lo
# necesitan los servidores MCP que se lanzan con `npx`.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        git \
        gnupg \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key \
        -o /usr/share/keyrings/nodesource.asc \
    && echo "deb [signed-by=/usr/share/keyrings/nodesource.asc] https://deb.nodesource.com/node_20.x nodistro main" \
        > /etc/apt/sources.list.d/nodesource.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends nodejs \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Usuario sin privilegios: ni la TUI ni las tools necesitan root.
RUN useradd --create-home --uid 1000 --shell /bin/bash appuser

WORKDIR /app
RUN chown appuser:appuser /app

# Cache de dependencias: solo pyproject/uv.lock antes de copiar el código.
COPY --chown=appuser:appuser pyproject.toml uv.lock ./
USER appuser
RUN uv sync --frozen --no-dev --no-install-project

# Código de la aplicación y proyecto editable ya instalado.
COPY --chown=appuser:appuser . .
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"

# Puerto reservado por si más adelante se expone una API.
EXPOSE 8000

# La TUI necesita una terminal interactiva (`docker run -it`).
CMD ["python", "-m", "app.main"]
