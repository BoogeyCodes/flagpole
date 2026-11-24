# Serve the flagpole dashboard and API, backed by a SQLite database on a mounted volume.
FROM python:3.12-slim

WORKDIR /app

# Install the package with its web extra (Jinja + python-multipart for the dashboard).
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[web]"

# Flags live in /data so they survive container restarts when the volume is mounted.
VOLUME ["/data"]
ENV FLAGPOLE_DB=/data/flagpole.db
EXPOSE 8000

CMD ["sh", "-c", "flagpole serve --db \"$FLAGPOLE_DB\" --host 0.0.0.0 --port 8000"]
