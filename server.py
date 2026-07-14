import http.server
import socketserver
import urllib.request
import urllib.parse
import json
import re
import os

PORT = 8008

class AdvancedPlayerHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        # Parse path
        parsed_url = urllib.parse.urlparse(self.path)
        
        # Check if it is the metadata proxy endpoint
        if parsed_url.path == '/api/suno-metadata':
            query_params = urllib.parse.parse_qs(parsed_url.query)
            uuid = query_params.get('uuid', [None])[0]
            
            if not uuid:
                self.send_error(400, "Bad Request: Missing uuid parameter")
                return
                
            try:
                # Fetch public song page directly from Suno
                target_url = f"https://suno.com/song/{uuid}"
                req = urllib.request.Request(
                    target_url, 
                    headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36'}
                )
                
                with urllib.request.urlopen(req, timeout=10) as response:
                    html = response.read().decode('utf-8')
                
                # Rebuild RSC React Server Component chunks
                chunks = []
                matches = re.findall(r'self\.__next_f\.push\(\[1,\s*"(.*?)"\]\)', html)
                for match in matches:
                    escaped = match.replace('\\"', '"').replace('\\\\', '\\')
                    chunks.append(escaped)
                
                full_payload = "".join(chunks)
                
                # Extract clip JSON utilizing robust open-close brace counter
                clip_json = self.extract_clip_json(full_payload)
                
                if clip_json:
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json; charset=utf-8')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    self.wfile.write(clip_json.encode('utf-8'))
                else:
                    self.send_error(404, "Not Found: Clip payload not found in page data")
                    
            except Exception as e:
                self.send_error(500, f"Server Error: {str(e)}")
            return
            
        # Default static file handler fallback
        super().do_GET()

    def extract_clip_json(self, text):
        start_idx = text.find('{"clip":')
        if start_idx == -1:
            return None
        
        brace_count = 0
        end_idx = -1
        for i in range(start_idx, len(text)):
            char = text[i]
            if char == '{':
                brace_count += 1
            elif char == '}':
                brace_count -= 1
                if brace_count == 0:
                    end_idx = i + 1
                    break
                    
        if end_idx != -1:
            return text[start_idx:end_idx]
        return None

# Start server
socketserver.TCPServer.allow_reuse_address = True
with socketserver.TCPServer(("", PORT), AdvancedPlayerHandler) as httpd:
    print(f"ZEN Advanced Player Server running locally at http://localhost:{PORT}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
        httpd.shutdown()
