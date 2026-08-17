# Paste this into a NEW Colab cell - uses Cloudflare Tunnel (no signup needed!)

# Install dependencies
get_ipython().system('pip install -q fastapi uvicorn websockets')
get_ipython().system('wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O cloudflared')
get_ipython().system('chmod +x cloudflared')

import json
import subprocess
import time
import uvicorn
from fastapi import FastAPI, WebSocket
from threading import Thread
import re

app = FastAPI()

@app.get("/health")
async def health():
    return {"status": "healthy", "backend": "colab", "models_loaded": True}

@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    print("✅ Client connected!")
    await websocket.send_text('{"type":"connection_established","message":"Connected to Colab backend"}')
    
    while True:
        try:
            data = json.loads(await websocket.receive_text())
            if data.get("type") == "audio_chunk":
                print(f"📥 Received chunk {data.get('chunk_id')}")
                await websocket.send_text(json.dumps({
                    "type": "dubbed_audio",
                    "chunk_id": data["chunk_id"],
                    "audio_data": data["audio_data"],
                    "metadata": {"processing_time_ms": 50, "confidence": 0.95}
                }))
                print(f"📤 Sent chunk {data.get('chunk_id')}")
        except Exception as e:
            print(f"❌ Error: {e}")
            break

# Start server in background
def run_server():
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="critical")

print("🚀 Starting server...")
Thread(target=run_server, daemon=True).start()
time.sleep(3)

# Start Cloudflare tunnel
print("🌐 Creating Cloudflare tunnel...")
tunnel_process = subprocess.Popen(
    ['./cloudflared', 'tunnel', '--url', 'http://localhost:8000'],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True
)

# Wait for tunnel URL
ws_url = None
for _ in range(30):
    line = tunnel_process.stderr.readline()
    if 'trycloudflare.com' in line:
        match = re.search(r'https://([a-z0-9-]+\.trycloudflare\.com)', line)
        if match:
            https_url = match.group(0)
            ws_url = https_url.replace('https://', 'wss://') + '/ws'
            break
    time.sleep(0.5)

if ws_url:
    print("\n" + "="*70)
    print("✅ SERVER READY - COPY THE URL BELOW:")
    print("="*70)
    print(f"\n📡 WebSocket URL:\n\n   {ws_url}\n")
    print("="*70)
    print("\n📋 NEXT STEPS:")
    print("1. Copy the URL above")
    print("2. Chrome → chrome://extensions/ → Sinhala Dubber → Options")
    print("3. Add backend with this URL")
    print("4. Go to YouTube and test!")
    print("\n⚠️  Keep this notebook running\n")
else:
    print("❌ Failed to get tunnel URL. Check output above.")

# Keep alive
while True:
    time.sleep(60)
