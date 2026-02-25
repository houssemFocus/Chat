#!/usr/bin/env python3
"""
GPU Monitor Service - Exposes nvidia-smi data via HTTP API.
Run this script on each VM to expose GPU process information.

Usage:
    python gpu_monitor_service.py [--port 9876]

Then access: http://<vm-ip>:9876/gpu-status
"""

import subprocess
import re
import json
import argparse
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime


def get_nvidia_smi_output():
    """Run nvidia-smi and return raw output."""
    try:
        result = subprocess.run(
            ['nvidia-smi'],
            capture_output=True,
            text=True,
            timeout=10
        )
        return result.stdout, result.stderr
    except Exception as e:
        return None, str(e)


def parse_nvidia_smi_processes(output: str) -> list:
    """Parse nvidia-smi output to extract GPU processes."""
    processes = []
    # Format: |    0   N/A  N/A   1397   G   /usr/lib/xorg/Xorg    83MiB |
    process_pattern = re.compile(
        r'\|\s+(\d+)\s+(N/A|\d+)\s+(N/A|\d+)\s+(\d+)\s+([CGM])\s+(.+?)\s+(\d+)MiB\s+\|'
    )
    for line in output.split('\n'):
        match = process_pattern.search(line)
        if match:
            processes.append({
                'gpu': int(match.group(1)),
                'gi_id': match.group(2),
                'ci_id': match.group(3),
                'pid': int(match.group(4)),
                'type': match.group(5),
                'process_name': match.group(6).strip(),
                'gpu_memory_mb': int(match.group(7)),
            })
    return processes


def get_gpu_status():
    """Get full GPU status including processes."""
    output, error = get_nvidia_smi_output()
    
    if output is None:
        return {
            'success': False,
            'error': error,
            'processes': [],
            'timestamp': datetime.now().isoformat()
        }
    
    if 'NVIDIA-SMI' not in output:
        return {
            'success': False,
            'error': error or 'nvidia-smi not available',
            'processes': [],
            'timestamp': datetime.now().isoformat()
        }
    
    processes = parse_nvidia_smi_processes(output)
    return {
        'success': True,
        'processes': processes,
        'raw_output': output,
        'timestamp': datetime.now().isoformat()
    }


class GPUMonitorHandler(BaseHTTPRequestHandler):
    """HTTP request handler for GPU monitoring."""
    
    def do_GET(self):
        if self.path == '/gpu-status' or self.path == '/':
            status = get_gpu_status()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(status, indent=2).encode())
        elif self.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'status': 'ok'}).encode())
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {args[0]}")


def main():
    parser = argparse.ArgumentParser(description='GPU Monitor Service')
    parser.add_argument('--port', type=int, default=7600, help='Port to listen on')
    parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    args = parser.parse_args()
    
    server = HTTPServer((args.host, args.port), GPUMonitorHandler)
    print(f"GPU Monitor Service starting on http://{args.host}:{args.port}")
    print(f"Endpoints:")
    print(f"  GET /gpu-status - Get GPU processes")
    print(f"  GET /health     - Health check")
    print()
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


if __name__ == '__main__':
    main()

