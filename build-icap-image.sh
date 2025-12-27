#!/bin/bash
# Build script for Squid with ICAP support

set -e

IMAGE_NAME="venkatagopiy/squid-ssl-proxy"
IMAGE_TAG="latest"
PLATFORM="linux/amd64"

echo "Building Squid with ICAP support..."
echo "Image: ${IMAGE_NAME}:${IMAGE_TAG}"
echo "Platform: ${PLATFORM}"
echo ""

# Build the image (use --no-cache to ensure fresh build with ICAP)
docker buildx build \
    --platform ${PLATFORM} \
    --no-cache \
    -t ${IMAGE_NAME}:${IMAGE_TAG} \
    --push \
    .

echo ""
echo "Build complete! Image pushed to: ${IMAGE_NAME}:${IMAGE_TAG}"
echo ""
echo "To verify ICAP support, run:"
echo "  docker run --rm ${IMAGE_NAME}:${IMAGE_TAG} squid -v | grep -i icap"
echo ""
echo "You should see '--enable-icap-client' in the output."

