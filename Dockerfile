# Use an official Python runtime as a parent image
ARG HTTP_PROXY
ARG HTTPS_PROXY
ARG NO_PROXY
FROM python:3.12-slim
ENV http_proxy=$HTTP_PROXY
ENV https_proxy=$HTTPS_PROXY
ENV no_proxy=$NO_PROXY



# Set the working directory in the container
WORKDIR /app


# Install system dependencies that might be needed by Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy the requirements file into the container
COPY requirements.txt .

# Install any needed packages specified in requirements.txt
# We use --no-cache-dir to keep the image size small
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the backend application code into the container
COPY ./bias_aware_backend /app/bias_aware_backend

# Make port 5000 available to the world outside this container
EXPOSE 5000

# The command to run when the container starts will be defined in docker-compose.yml
