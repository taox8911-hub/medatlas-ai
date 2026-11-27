FROM python:3.10-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app/backend:/app

# OpenCV / RapidOCR runtime libraries and fonts.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY backend /app/backend
COPY modules /app/modules
COPY models /app/models
COPY scripts /app/scripts
COPY tests /app/tests

RUN chmod +x /app/backend/entrypoint.sh

WORKDIR /app/backend

EXPOSE 8000
ENTRYPOINT ["/app/backend/entrypoint.sh"]
