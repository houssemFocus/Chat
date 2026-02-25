# GPU Monitor Service

A lightweight HTTP service that exposes nvidia-smi GPU process information via REST API.

## Installation on VMs

### Quick Setup (run on each VM)

```bash
# Copy the script
sudo mkdir -p /opt/gpu-monitor
sudo cp gpu_monitor_service.py /opt/gpu-monitor/
sudo chmod +x /opt/gpu-monitor/gpu_monitor_service.py

# Install systemd service
sudo cp gpu-monitor.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable gpu-monitor
sudo systemctl start gpu-monitor

# Check status
sudo systemctl status gpu-monitor
```

### Test the API

```bash
curl http://localhost:9876/gpu-status
```

## API Endpoints

### GET /gpu-status
Returns GPU process information in JSON format.

Response:
```json
{
  "success": true,
  "processes": [
    {
      "gpu": 0,
      "gi_id": "N/A",
      "ci_id": "N/A",
      "pid": 1397,
      "type": "G",
      "process_name": "/usr/lib/xorg/Xorg",
      "gpu_memory_mb": 83
    }
  ],
  "timestamp": "2026-02-11T12:00:00"
}
```

### GET /health
Health check endpoint.

## Port
Default: 9876

Change with: `python gpu_monitor_service.py --port 8888`

