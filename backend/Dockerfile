# Backend Dockerfile for ChatApp
FROM python:3.11.9-slim-bookworm

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p user_files generated_files miniverse_stores vector_store saved_responses certs

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV FLASK_APP=app.py
ENV LLMVERSE_BASE_URL=http://host.docker.internal:11434

# Expose port (7000 for Flask)
EXPOSE 7000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:7000/api/health || exit 1

# Create startup script
RUN echo '#!/bin/bash\n\
    # Start Flask application\n\
    echo "Starting Flask application..."\n\
    exec python app.py --production\n\
    exec python app.py --production\n\
    ' > /app/start.sh && chmod +x /app/start.sh

# Run the startup script
CMD ["/bin/bash", "/app/start.sh"]

