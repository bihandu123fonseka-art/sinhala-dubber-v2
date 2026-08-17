#!/bin/bash

# Deployment script for Hugging Face Spaces
# This script helps deploy the backend to HF Spaces

set -e

echo "🚀 Sinhala Dubber - HuggingFace Spaces Deployment Script"
echo "========================================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if huggingface-cli is installed
if ! command -v huggingface-cli &> /dev/null; then
    echo -e "${RED}❌ huggingface-cli not found!${NC}"
    echo "Install it with: pip install huggingface_hub"
    exit 1
fi

echo -e "${GREEN}✅ huggingface-cli found${NC}"

# Check if user is logged in
if ! huggingface-cli whoami &> /dev/null; then
    echo -e "${YELLOW}⚠️  Not logged in to Hugging Face${NC}"
    echo "Please run: huggingface-cli login"
    exit 1
fi

USERNAME=$(huggingface-cli whoami | head -n 1)
echo -e "${GREEN}✅ Logged in as: ${USERNAME}${NC}"

# Ask for space name
read -p "Enter Space name (default: sinhala-dubber-backend): " SPACE_NAME
SPACE_NAME=${SPACE_NAME:-sinhala-dubber-backend}

SPACE_ID="${USERNAME}/${SPACE_NAME}"

echo ""
echo "Space ID: ${SPACE_ID}"
echo "Space URL: https://huggingface.co/spaces/${SPACE_ID}"
echo ""

# Check if space exists
echo "🔍 Checking if Space exists..."
if huggingface-cli repo info --repo-type space "${SPACE_ID}" &> /dev/null; then
    echo -e "${YELLOW}⚠️  Space already exists${NC}"
    read -p "Do you want to update it? (y/n): " UPDATE
    if [ "$UPDATE" != "y" ]; then
        echo "Deployment cancelled"
        exit 0
    fi
else
    echo -e "${GREEN}✅ Space doesn't exist, will create new one${NC}"
    
    # Create new space
    echo "📝 Creating new Space..."
    huggingface-cli repo create "${SPACE_NAME}" --type space --space-sdk docker
fi

# Clone or update the space
TEMP_DIR=$(mktemp -d)
echo "📂 Working directory: ${TEMP_DIR}"

echo "📥 Cloning Space repository..."
cd "${TEMP_DIR}"
git clone "https://huggingface.co/spaces/${SPACE_ID}" .

# Copy files
echo "📋 Copying files..."
cp ../../app.py .
cp ../../Dockerfile .
cp ../../requirements.txt .
cp ../../config.yaml .
cp ../../README.md .

# Create .gitignore if it doesn't exist
if [ ! -f .gitignore ]; then
    cat > .gitignore << EOF
__pycache__/
*.py[cod]
.env
*.log
.DS_Store
EOF
fi

# Git operations
echo "📝 Committing changes..."
git add .
git commit -m "Update Sinhala Dubber backend - $(date +%Y-%m-%d)"

# Push to Hugging Face
echo "📤 Pushing to Hugging Face Spaces..."
git push

echo ""
echo -e "${GREEN}✅ Deployment successful!${NC}"
echo ""
echo "Your Space will be available at:"
echo "https://huggingface.co/spaces/${SPACE_ID}"
echo ""
echo "WebSocket endpoint:"
echo "wss://${USERNAME}-${SPACE_NAME}.hf.space/ws"
echo ""
echo "⏳ Note: First build may take 10-15 minutes"
echo "   GPU allocation happens after build completes"
echo ""
echo "📊 Monitor your Space at:"
echo "https://huggingface.co/spaces/${SPACE_ID}/logs"
echo ""

# Cleanup
cd -
rm -rf "${TEMP_DIR}"

echo -e "${GREEN}🎉 Done!${NC}"
