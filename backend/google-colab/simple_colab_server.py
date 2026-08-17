"""
Simple Colab Server - Minimal setup for testing
Run this in a Colab cell to get a quick backend running
"""

# Install dependencies
print("📦 Installing dependencies...")
import subprocess
import sys

packages = [
    "fastapi",
    "uvicorn[standard]",
    "websockets",
    "pyngrok",
    "nest-asyncio"
]

for package in packages:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", package])

print("✅ Dependencies installed!\n")

# Import libraries
import asyncio
import json
import time
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pyngrok import ngrok
import nest_asyncio
import uvicorn
from threading import Thread

# Allow nested event loops (required for Colab)
nest_asyncio.apply()

# Create FastAPI app
app = FastAPI(title="Sinhala Dubber - Simple Test Backend")

# CORS for Chrome extension
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple state
class State:
    def __init__(self):
        self.connections = set()
        self.start_time = time.time()

state = State()

@app.get("/")
async def root():
    return {
        "service": "Sinhala Dubber Test Backend",
        "status": "running",
        "message": "Simple test server - models not loaded yet"
    }

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "models_loaded": False,  # Placeholder for now
        "gpu_available": False,
        "active_connections": len(state.connections),
        "uptime_seconds": time.time() - state.start_time,
        "backend": "google-colab-simple"
    }

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    state.connections.add(websocket)
    
    print(f"🔌 New connection (Total: {len(state.connections)})")
    
    await websocket.send_json({
        "type": "connection_established",
        "message": "Connected to simple test backend",
        "backend": "colab-simple"
    })
    
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get("type") == "ping":
                await websocket.send_json({"type": "pong", "timestamp": time.time()})
            
            elif message.get("type") == "audio_chunk":
                # Echo back for now (placeholder)
                await websocket.send_json({
                    "type": "dubbed_audio",
                    "chunk_id": message.get("chunk_id"),
                    "audio_data": message.get("audio_data"),
                    "metadata": {
                        "source_text": "Test",
                        "translated_text": "පරීක්ෂණය",
                        "detected_language": "en",
                        "processing_time_ms": 100,
                        "backend": "colab-simple",
                        "note": "Echo mode - models not loaded yet"
                    }
                })
    
    except WebSocketDisconnect:
        print(f"🔌 Connection closed")
    finally:
        state.connections.discard(websocket)

def run_server():
    """Run FastAPI server"""
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

# Start server in background thread
print("🚀 Starting server...")
server_thread = Thread(target=run_server, daemon=True)
server_thread.start()

# Wait for server to start
time.sleep(3)

# Create ngrok tunnel
print("\n🌐 Creating ngrok tunnel...")
try:
    public_url = ngrok.connect(8000)
    ws_url = str(public_url).replace("https://", "wss://").replace("http://", "ws://")
    
    print("\n" + "="*60)
    print("✅ SERVER IS READY!")
    print("="*60)
    print(f"\n📡 Public URL: {public_url}")
    print(f"🔗 WebSocket URL: {ws_url}/ws")
    print(f"\n⚠️  IMPORTANT: Keep this cell running!")
    print("="*60 + "\n")
    
    print("📋 Next steps:")
    print("1. Copy the WebSocket URL above")
    print("2. Open Chrome extension settings")
    print("3. Add backend with URL: " + ws_url + "/ws")
    print("4. Test connection")
    print("5. Go to YouTube and try it!")
    
except Exception as e:
    print(f"❌ Failed to create ngrok tunnel: {e}")
    print("\n💡 Try getting a free ngrok token:")
    print("1. Sign up at: https://dashboard.ngrok.com/signup")
    print("2. Get your token from: https://dashboard.ngrok.com/get-started/your-authtoken")
    print("3. Run: ngrok.set_auth_token('YOUR_TOKEN')")

# Keep running
print("\n⏳ Server running... (Press Ctrl+C to stop)")
try:
    while True:
        time.sleep(60)
        print(f"💚 Server alive - {len(state.connections)} active connections")
except KeyboardInterrupt:
    print("\n👋 Server stopped")
