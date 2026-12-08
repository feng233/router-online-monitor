FROM python:3.12-slim

LABEL org.opencontainers.image.title="Router Online Monitor" \
      org.opencontainers.image.description="Multi-router client online timeline with 24h bars, SQLite persistence and date history." \
      org.opencontainers.image.version="1.0.0" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Asia/Shanghai \
    PORT=8080 \
    BIND=0.0.0.0 \
    DATA_DIR=/data \
    RETENTION_DAYS=365

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app

WORKDIR /app
COPY app ./app

RUN mkdir -p /data && chown -R app:app /app /data

USER app

VOLUME ["/data"]
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=8s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT', '8080'), timeout=4).read()" || exit 1

CMD ["python", "-m", "app.server"]
