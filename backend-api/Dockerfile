# Dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    python3-lxml \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir gevent gunicorn gevent-websocket pymongo flask flask-cors flask-socketio redis

COPY ./bias_aware_backend /app/bias_aware_backend
WORKDIR /app

# Cloud Run exposes $PORT
ENV PORT=8080

# Run Gunicorn with gevent for SocketIO
CMD exec gunicorn \
    --worker-class geventwebsocket.gunicorn.workers.GeventWebSocketWorker \
    --bind 0.0.0.0:$PORT \
    bias_aware_backend.app.main:app
