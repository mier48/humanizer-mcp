ARG PYTHON_IMAGE=python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
FROM ghcr.io/astral-sh/uv:0.12.0@sha256:606e70c71c852d03f611b1e56a195d08648507018a7057fab82c4974c4eae105 AS uv
FROM ${PYTHON_IMAGE} AS builder

COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE NOTICE.md THIRD_PARTY_NOTICES.md ./
COPY src/ src/
ARG INSTALL_OPENAI=0
RUN --mount=type=cache,target=/root/.cache/uv \
    case "$INSTALL_OPENAI" in \
        0) set -- ;; \
        1) set -- --extra openai ;; \
        *) exit 2 ;; \
    esac && uv sync --locked --no-dev --no-editable --python /usr/local/bin/python3.12 "$@"

FROM ${PYTHON_IMAGE} AS runtime
RUN groupadd -g 10001 humanizer && \
    useradd --no-log-init -u 10001 -g humanizer -m -s /usr/sbin/nologin humanizer
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY LICENSE NOTICE.md THIRD_PARTY_NOTICES.md /usr/share/doc/humanizer-mcp/
ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/home/humanizer \
    HUMANIZER_TRANSPORT=http HUMANIZER_HOST=0.0.0.0 HUMANIZER_PORT=8000
USER 10001:10001
EXPOSE 8000
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['HUMANIZER_PORT']+'/healthz', timeout=2).close()"]
ENTRYPOINT ["humanizer-mcp"]
