#!/bin/bash
# Quick setup script for Google Colab
# Run this to set up the Sinhala Dubber backend

echo "🚀 Setting up Sinhala Dubber on Google Colab..."

# Check for GPU
if command -v nvidia-smi &> /dev/null; then
    echo "✅ GPU detected:"
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
else
    echo "⚠️  No GPU detected! Please enable GPU in Colab settings."
    echo "   Runtime → Change runtime type → T4 GPU"
    exit 1
fi

# Install dependencies
echo ""
echo "📦 Installing dependencies..."
pip install -q -r requirements.txt

# Clone repository if not exists
if [ ! -d "../../" ]; then
    echo ""
    echo "📥 Cloning repository..."
    git clone https://github.com/yourusername/sinhala-dubber-v2.git /content/sinhala-dubber-v2
    cd /content/sinhala-dubber-v2/backend/google-colab
fi

# Add to Python path
export PYTHONPATH="/content/sinhala-dubber-v2/backend/shared:$PYTHONPATH"

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Run: python colab_server.py"
echo "2. In another cell, set up ngrok tunnel"
echo "3. Copy the WebSocket URL to your Chrome extension"

