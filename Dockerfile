FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip install --no-cache-dir ".[all]" && \
    useradd --create-home --uid 10001 mcai && \
    mkdir -p /data && \
    chown -R mcai:mcai /data

USER mcai
VOLUME ["/data"]
WORKDIR /data
ENTRYPOINT ["mcai"]
CMD ["--help"]
