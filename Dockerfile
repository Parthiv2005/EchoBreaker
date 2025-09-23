FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    python3-lxml \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir gevent gunicorn gevent-websocket celery redis pymongo flask-socketio flask-cors

# Copy download script & run it to preload models
COPY models/ /app/models/

# Copy backend app
COPY ./bias_aware_backend /app/bias_aware_backend

ENV PORT=8080
