# Primo MCP server over Streamable HTTP, for remote MCP clients such as
# Claude custom connectors. Runs on Render, a Towson VM, Kubernetes, etc.
#
#   docker build -t primo-mcp .
#   docker run -p 8000:8000 -e MCP_ALLOWED_HOSTS=your.hostname primo-mcp
#
# Put TLS (HTTPS on port 443) in front of it: the hosting platform's load
# balancer, or a reverse proxy such as Caddy or nginx.

FROM python:3.12-slim

RUN pip install --no-cache-dir "uv>=0.8,<1"

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

# Dependencies first (cached layer), then the project, from the lockfile.
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev

RUN useradd --create-home --uid 10001 app
USER app

ENV PATH="/app/.venv/bin:$PATH" \
    MCP_TRANSPORT=streamable-http \
    MCP_HOST=0.0.0.0 \
    PORT=8000 \
    MCP_STATELESS=true \
    PRIMO_RAG_MAX_SESSIONS=500

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=4)"

CMD ["primo-mcp-server"]
