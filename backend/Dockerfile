# Backend Dockerfile for ChatApp
FROM python:3.11.9-slim-bookworm

# Set working directory
WORKDIR /app

# Install system dependencies including Java for adservice.jar
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    build-essential \
    libpq-dev \
    curl \
    default-jre \
    python3-pkg-resources \
    && rm -rf /var/lib/apt/lists/*

# Fix for pkg_resources not found in python 3.11 with newer setuptools
ENV PYTHONPATH=/usr/lib/python3/dist-packages

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --trusted-host pypi.org --trusted-host pypi.python.org --trusted-host files.pythonhosted.org --no-cache-dir uv setuptools \
    && uv pip install --system --no-cache -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p user_files generated_files miniverse_stores vector_store saved_responses certs

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV FLASK_APP=app.py
ENV OLLAMA_BASE_URL=http://host.docker.internal:11434

# AD Service configuration
ENV AD_API_URL=http://localhost:8080/auth/login
ENV AD_API_TIMEOUT=30

# Expose ports (7000 for Flask, 8080 for AD service)
EXPOSE 7000 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:7000/api/health || exit 1

# Create startup script
RUN echo '#!/bin/bash\n\
    # Start AD service in background\n\
    if [ -f /app/adservice.jar ]; then\n\
    echo "Starting AD service..."\n\
    java -jar /app/adservice.jar &\n\
    sleep 5\n\
    echo "AD service started on port 8080"\n\
    else\n\
    echo "WARNING: adservice.jar not found, AD authentication will not work"\n\
    fi\n\
    \n\
    # Start Flask application\n\
    echo "Starting Flask application..."\n\
    exec python app.py --production\n\
    ' > /app/start.sh && chmod +x /app/start.sh

# Run the startup script
CMD ["/bin/bash", "/app/start.sh"]

