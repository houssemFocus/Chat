from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.request
import urllib.error
import sys

class ProxyHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        self.forward_request('GET')

    def do_POST(self):
        self.forward_request('POST')

    def do_PUT(self):
        self.forward_request('PUT')

    def do_DELETE(self):
        self.forward_request('DELETE')

    def forward_request(self, method):
        # Target URL pointing directly to local Ollama on loopback
        target_url = f"http://127.0.0.1:11434{self.path}"
        
        # Read request body if present
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length > 0 else None
        
        # Prepare headers for the remote request
        headers = {}
        for key, val in self.headers.items():
            if key.lower() not in ('host', 'content-length', 'connection'):
                headers[key] = val
        
        # Create request object
        req = urllib.request.Request(target_url, data=body, headers=headers, method=method)
        
        try:
            with urllib.request.urlopen(req) as response:
                # Send headers back to client
                self.send_response(response.status)
                for key, val in response.headers.items():
                    if key.lower() not in ('transfer-encoding', 'connection'):
                        self.send_header(key, val)
                self.end_headers()
                
                # Stream the response back in chunks
                while True:
                    chunk = response.read(4096)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    
        except urllib.error.HTTPError as e:
            # Handle HTTP errors gracefully
            self.send_response(e.code)
            for key, val in e.headers.items():
                self.send_header(key, val)
            self.end_headers()
            self.wfile.write(e.read())
            
        except Exception as e:
            # General connection failure
            self.send_response(500)
            self.end_headers()
            self.wfile.write(f"Proxy Connection Error: {str(e)}".encode('utf-8'))

def run(port=11435):
    server_address = ('0.0.0.0', port)
    httpd = HTTPServer(server_address, ProxyHandler)
    print(f"[+] HTTP Local Bridge running on port {port}...")
    print(f"[+] Proxying client requests to local http://127.0.0.1:11434")
    print("[+] Press Ctrl+C to stop.")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Shutting down bridge...")
    finally:
        httpd.server_close()

if __name__ == '__main__':
    run()
