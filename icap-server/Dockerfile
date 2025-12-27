FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN pip install --no-cache-dir flask requests

# Copy ICAP server script
COPY icap_server.py /app/
COPY start.sh /app/

RUN chmod +x /app/start.sh

EXPOSE 1344

CMD ["/app/start.sh"]

