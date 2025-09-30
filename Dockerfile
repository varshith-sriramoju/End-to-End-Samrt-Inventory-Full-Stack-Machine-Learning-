ARG PYTHON_VERSION=3.11-slim
FROM python:${PYTHON_VERSION}

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Set work directory
WORKDIR /app

# Install system dependencies (mysql client libs, build tools) then clean
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       default-libmysqlclient-dev \
       pkg-config \
       build-essential \
       curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for better layer caching
COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy project source
COPY . .

## Static & media directories (collectstatic deferred to runtime entrypoint for dev/prod logic)
RUN mkdir -p /app/staticfiles /app/media

## Create non-root user early (but after deps) & adjust ownership
RUN adduser --disabled-password --gecos '' smartinventory \
    && chown -R smartinventory:smartinventory /app
USER smartinventory

# Expose port (APP_PORT default 3001)
EXPOSE 3001

# Default network params (use 0.0.0.0 inside container)
ENV APP_HOST=127.0.0.1 \
    APP_PORT=3001 \
    GUNICORN_WORKERS=3 \
    GUNICORN_TIMEOUT=120

# Let compose entrypoint script decide runserver vs gunicorn; keep fallback
CMD ["/bin/sh", "-c", "gunicorn smartinventory.wsgi:application --bind ${APP_HOST}:${APP_PORT} --workers ${GUNICORN_WORKERS} --timeout ${GUNICORN_TIMEOUT}"]