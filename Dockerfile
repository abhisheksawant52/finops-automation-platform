# syntax=docker/dockerfile:1

# --- Build stage -----------------------------------------------------------
FROM python:3.14-slim AS builder

WORKDIR /app
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

COPY pyproject.toml README.md ./
COPY src ./src

# Build a wheel and install it into an isolated prefix we can copy later.
RUN python -m pip install --upgrade pip build \
    && python -m build --wheel --outdir /dist \
    && pip install --prefix=/install /dist/*.whl

# --- Runtime stage ---------------------------------------------------------
FROM python:3.14-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/usr/local/bin:${PATH}"

# Create an unprivileged user to run the service.
RUN groupadd --system finops && useradd --system --gid finops --home /app finops

WORKDIR /app
COPY --from=builder /install /usr/local

USER finops

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"

CMD ["finops"]
