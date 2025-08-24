# Use the official Python image
FROM python:3.12-slim

# Set the working directory in the container
WORKDIR /app

# --- EDIT: Add proxy settings for the build process ---
# These ARGs are passed from docker-compose.yml
ARG HTTP_PROXY
ARG HTTPS_PROXY
ARG NO_PROXY

# Set environment variables for the proxy
ENV HTTP_PROXY=$HTTP_PROXY
ENV HTTPS_PROXY=$HTTPS_PROXY
ENV NO_PROXY=$NO_PROXY

# Install build-essential for compiling dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- EDIT: Copy and run the model download script ---
COPY download_models.py .
RUN python download_models.py

# Copy the application code into the container
COPY ./bias_aware_backend /app/bias_aware_backend

# The command to run the application will be provided by docker-compose
