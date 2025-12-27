#!/bin/bash
set -e

LOG_DIR=/var/log/icap
mkdir -p $LOG_DIR

echo "Starting ICAP Server..."
echo "Listening on port 1344"
echo "Logging full payloads to: $LOG_DIR/payloads.log"
echo ""

python3 /app/icap_server.py
