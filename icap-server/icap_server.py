#!/usr/bin/env python3
"""
ICAP Server for capturing full HTTP request/response payloads
Receives requests from Squid via ICAP protocol and logs full payloads
"""

import json
import sys
import re
import socket
from datetime import datetime
from urllib.parse import unquote

LOG_FILE = "/var/log/icap/payloads.log"

def setup_logging():
    """Ensure log directory exists"""
    import os
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

def log_payload(payload):
    """Log payload to file in JSON format"""
    try:
        with open(LOG_FILE, 'a') as f:
            json.dump(payload, f, indent=2)
            f.write('\n\n')
            f.flush()
        print(f"Logged payload: {payload.get('type', 'UNKNOWN')} - {payload.get('request', {}).get('method', 'N/A')} {payload.get('request', {}).get('url', 'N/A')[:50]}", file=sys.stderr)
    except Exception as e:
        print(f"Error logging: {e}", file=sys.stderr)

def parse_icap_message(data):
    """Parse ICAP message to extract HTTP request/response"""
    payload = {
        'timestamp': datetime.utcnow().isoformat(),
        'request': {},
        'response': {}
    }
    
    lines = data.split('\r\n')
    if not lines:
        return None
    
    # Parse ICAP request line
    icap_line = lines[0]
    if 'REQMOD' in icap_line:
        payload['type'] = 'REQMOD'
        payload['icap_method'] = 'REQMOD'
    elif 'RESPMOD' in icap_line:
        payload['type'] = 'RESPMOD'
        payload['icap_method'] = 'RESPMOD'
    elif 'OPTIONS' in icap_line:
        return {'type': 'OPTIONS', 'timestamp': datetime.utcnow().isoformat()}
    else:
        payload['type'] = 'UNKNOWN'
    
    # Find HTTP message start
    http_start = data.find('HTTP/')
    if http_start == -1:
        return payload
    
    # Extract HTTP message
    http_section = data[http_start:]
    
    # Parse HTTP request
    req_match = re.search(r'^([A-Z]+)\s+(.+?)\s+HTTP/(\d\.\d)', http_section, re.MULTILINE)
    if req_match:
        payload['request']['method'] = req_match.group(1)
        payload['request']['url'] = unquote(req_match.group(2))
        payload['request']['version'] = req_match.group(3)
    
    # Extract headers
    header_end = http_section.find('\r\n\r\n')
    if header_end != -1:
        headers_text = http_section[:header_end]
        headers = {}
        for line in headers_text.split('\r\n'):
            if ':' in line:
                key, value = line.split(':', 1)
                headers[key.strip()] = value.strip()
        payload['request']['headers'] = headers
        
        # Extract body (if present)
        body_start = header_end + 4
        if body_start < len(http_section):
            body = http_section[body_start:]
            # Remove chunked encoding markers
            body = re.sub(r'^\d+[0-9a-fA-F]*\r\n', '', body, flags=re.MULTILINE)
            body = re.sub(r'^0\r\n\r\n$', '', body, flags=re.MULTILINE)
            # Limit body size for logging
            if len(body) > 50000:
                payload['request']['body'] = body[:50000] + "... [truncated]"
            else:
                payload['request']['body'] = body
    
    # Try to find HTTP response
    resp_match = re.search(r'HTTP/(\d\.\d)\s+(\d+)\s+(.+?)\r\n', http_section, re.MULTILINE)
    if resp_match:
        payload['response']['version'] = resp_match.group(1)
        payload['response']['status'] = int(resp_match.group(2))
        payload['response']['status_text'] = resp_match.group(3)
        
        # Extract response headers
        resp_header_start = resp_match.end()
        resp_header_end = http_section.find('\r\n\r\n', resp_header_start)
        if resp_header_end != -1:
            resp_headers_text = http_section[resp_header_start:resp_header_end]
            resp_headers = {}
            for line in resp_headers_text.split('\r\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    resp_headers[key.strip()] = value.strip()
            payload['response']['headers'] = resp_headers
            
            # Extract response body
            resp_body_start = resp_header_end + 4
            if resp_body_start < len(http_section):
                resp_body = http_section[resp_body_start:]
                resp_body = re.sub(r'^\d+[0-9a-fA-F]*\r\n', '', resp_body, flags=re.MULTILINE)
                resp_body = re.sub(r'^0\r\n\r\n$', '', resp_body, flags=re.MULTILINE)
                if len(resp_body) > 50000:
                    payload['response']['body'] = resp_body[:50000] + "... [truncated]"
                else:
                    payload['response']['body'] = resp_body
    
    return payload

def handle_icap_request(client_socket, addr):
    """Handle ICAP request from client"""
    try:
        # Set timeout to avoid hanging
        client_socket.settimeout(5.0)
        
        # Read request line first (ICAP requests start with method)
        data = b''
        request_line = b''
        
        # Read until we get the first line (ends with \r\n)
        while b'\r\n' not in request_line:
            chunk = client_socket.recv(1)
            if not chunk:
                return
            request_line += chunk
            if len(request_line) > 8192:  # Prevent buffer overflow
                return
        
        # Check if it's an OPTIONS request (most common first request from Squid)
        request_str = request_line.decode('utf-8', errors='ignore')
        
        if 'OPTIONS' in request_str.upper():
            # Read remaining headers for OPTIONS
            headers = request_line
            while b'\r\n\r\n' not in headers:
                chunk = client_socket.recv(1024)
                if not chunk:
                    break
                headers += chunk
                if len(headers) > 8192:
                    break
            
            # Send OPTIONS response
            response = "ICAP/1.0 200 OK\r\n"
            response += "Methods: REQMOD, RESPMOD\r\n"
            response += "Service: ICAP Server\r\n"
            response += "ISTag: \"W3E4R7U9L2N6\"\r\n"
            response += "Max-Connections: 100\r\n"
            response += "Options-TTL: 3600\r\n"
            response += "\r\n"
            client_socket.sendall(response.encode())
            print(f"ICAP OPTIONS request handled from {addr}", file=sys.stderr)
            return
        
        # For REQMOD/RESPMOD, read full message
        data = request_line
        while True:
            chunk = client_socket.recv(4096)
            if not chunk:
                break
            data += chunk
            # ICAP messages end with \r\n0\r\n\r\n for chunked encoding
            if b'\r\n0\r\n\r\n' in data:
                break
            # Also check for non-chunked messages (end with \r\n\r\n after headers)
            if len(data) > 100 and b'\r\n\r\n' in data[-100:]:
                # Check if it's a complete message
                parts = data.split(b'\r\n\r\n', 1)
                if len(parts) == 2:
                    # Check if body is complete (for non-chunked)
                    break
        
        if not data:
            return
        
        data_str = data.decode('utf-8', errors='ignore')
        
        # Parse and log payload
        payload = parse_icap_message(data_str)
        if payload and payload.get('type') != 'OPTIONS':
            log_payload(payload)
        
        # Return ICAP response (no modification - pass through)
        response = "ICAP/1.0 204 No Content\r\n"
        response += "ISTag: \"W3E4R7U9L2N6\"\r\n"
        response += "\r\n"
        client_socket.sendall(response.encode())
        
    except Exception as e:
        print(f"Error handling request: {e}", file=sys.stderr)
    finally:
        client_socket.close()

def main():
    setup_logging()
    
    # Create socket
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind(('0.0.0.0', 1344))
    server_socket.listen(10)
    
    print("ICAP Server listening on port 1344", file=sys.stderr)
    print(f"Logging to: {LOG_FILE}", file=sys.stderr)
    
    while True:
        try:
            client_socket, addr = server_socket.accept()
            handle_icap_request(client_socket, addr)
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
    
    server_socket.close()

if __name__ == '__main__':
    main()
