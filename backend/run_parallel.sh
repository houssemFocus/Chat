#!/bin/bash
# Run Flask app with true parallel inference support using Gunicorn

echo "🚀 Starting ChatApp with PARALLEL INFERENCE support"
echo "=================================================="
echo ""

# Kill any existing Flask/Gunicorn on port 5000
pkill -f "gunicorn.*app:app" 2>/dev/null
pkill -f "python.*app.py" 2>/dev/null
sleep 1

# Configuration
WORKERS=4        # Number of worker processes
THREADS=4        # Threads per worker (total: 4x4 = 16 parallel requests)
TIMEOUT=300      # 5 min timeout for long inference
PORT=7000

echo "Configuration:"
echo "  Workers:  $WORKERS"
echo "  Threads:  $THREADS per worker"
echo "  Total:    $((WORKERS * THREADS)) parallel requests possible"
echo "  Timeout:  ${TIMEOUT}s"
echo "  Port:     $PORT"
echo ""

# Run with Gunicorn
cd "$(dirname "$0")"
gunicorn app:app \
    --bind 127.0.0.1:$PORT \
    --workers $WORKERS \
    --threads $THREADS \
    --timeout $TIMEOUT \
    --keep-alive 5 \
    --access-logfile - \
    --error-logfile - \
    --log-level info \
    --capture-output

