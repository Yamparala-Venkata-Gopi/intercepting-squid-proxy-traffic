# Squid SSL Proxy with ICAP Support

A containerized Squid proxy server with SSL Bump (SSL interception) and ICAP (Internet Content Adaptation Protocol) support for full HTTP/HTTPS payload logging and observability.

## Features

- **SSL Bump**: Intercepts and decrypts SSL/TLS traffic for inspection
- **ICAP Integration**: Full request/response payload logging via ICAP server
- **Kubernetes Ready**: Complete K8s manifests for deployment
- **Dual Port Configuration**: 
  - Port 3128: Regular HTTP proxy
  - Port 4128: SSL Bump enabled proxy

## Architecture

```
Client → Squid Proxy (SSL Bump) → ICAP Server → Full Payload Logging
```

The Squid proxy intercepts SSL traffic, decrypts it, forwards to ICAP server for logging, then re-encrypts and forwards to the destination.

## Quick Start

### Build the Docker Image

```bash
./build-icap-image.sh
```

This builds and pushes the Squid image with ICAP support to Docker Hub.

### Deploy to Kubernetes

```bash
# Deploy Squid proxy
kubectl apply -f k8s/

# Deploy ICAP server
kubectl apply -f icap-server/k8s/
```

### View Logged Payloads

```bash
# View all captured payloads
kubectl exec -n icap-server deployment/icap-server -- cat /var/log/icap/payloads.log

# View formatted JSON (last entry)
kubectl exec -n icap-server deployment/icap-server -- sh -c 'tail -1 /var/log/icap/payloads.log | python3 -m json.tool'
```

## Configuration

### Squid Configuration

Edit `conf/squid.sample.conf` to customize:
- Proxy ports
- SSL certificate settings
- ICAP server endpoints
- Access control rules

### ICAP Server Configuration

The ICAP server logs all payloads to `/var/log/icap/payloads.log` in JSON format. Each entry includes:
- Timestamp
- Request headers and body
- Response headers and body (when available)
- HTTP method and URL

## Project Structure

```
.
├── Dockerfile                 # Squid proxy image with ICAP support
├── build-icap-image.sh        # Build script for Docker image
├── conf/                      # Squid configuration files
│   ├── squid.sample.conf     # Main Squid configuration
│   └── openssl.extra.cnf     # OpenSSL configuration
├── scripts/                   # Utility scripts
│   └── entrypoint.sh         # Container entrypoint
├── k8s/                       # Kubernetes manifests
│   ├── deployment.yaml        # Squid proxy deployment
│   ├── service.yaml          # Squid proxy service
│   ├── namespace.yaml        # Namespace definition
│   └── configmap.yaml        # Configuration map
└── icap-server/              # ICAP server implementation
    ├── Dockerfile            # ICAP server image
    ├── icap_server.py        # Python ICAP server
    ├── start.sh              # ICAP server startup script
    └── k8s/                  # ICAP server K8s manifests
```

## Use Cases

- **API Security Observability**: Capture complete request/response payloads for security analysis
- **Traffic Inspection**: Monitor and log all outbound traffic from Kubernetes clusters
- **Compliance**: Maintain audit logs of all HTTP/HTTPS communications
- **Debugging**: Full visibility into API calls and responses

## Important Notes

⚠️ **Legal Warning**: SSL interception (SSL Bump) has legal and ethical implications. Ensure you have proper authorization and comply with applicable laws and regulations before deploying.

⚠️ **Certificate Trust**: Clients must trust the Squid-generated CA certificate to avoid SSL errors. The certificate is generated automatically on first startup.

## License

This project is provided as-is for your use.
