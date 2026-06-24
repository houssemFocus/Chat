# ==========================================
# STAGE 1: Encrypt the code
# ==========================================
FROM python:3.10-slim as builder

WORKDIR /app
# Install PyArmor
RUN pip install pyarmor

# Copy your entire source code into the builder
COPY . .

# 1. Copy everything to a safe folder
# 2. Run PyArmor to encrypt all .py files
# 3. Overwrite the unencrypted .py files in the safe folder with the encrypted ones
RUN mkdir /obfuscated && \
    cp -r . /obfuscated && \
    pyarmor gen -O /tmp/dist -r . && \
    cp -r /tmp/dist/* /obfuscated/


# ==========================================
# STAGE 2: Final runtime image
# ==========================================
FROM python:3.10-slim

WORKDIR /app

# Install system dependencies required for building some python packages
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bypass SSL issues for tiktoken downloads
ENV TIKTOKEN_CACHE_DIR=/app/tiktoken_cache
RUN mkdir -p /app/tiktoken_cache && \
    python -c "import urllib.request, ssl, os, hashlib; \
ctx = ssl.create_default_context(); \
ctx.check_hostname = False; \
ctx.verify_mode = ssl.CERT_NONE; \
urls = ['https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken', 'https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken']; \
[open(os.path.join('/app/tiktoken_cache', hashlib.sha1(u.encode()).hexdigest()), 'wb').write(urllib.request.urlopen(u, context=ctx).read()) for u in urls]"

# CRITICAL: Only copy the obfuscated folder from the builder stage!
# Your raw code never enters this final image layer.
COPY --from=builder /obfuscated .

# Create data and models directories if they don't exist
RUN mkdir -p /app/data /app/models

# Expose ports for both the API (15002) and Reranker (15003)
EXPOSE 15002 15003
