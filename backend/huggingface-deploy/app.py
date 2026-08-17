import json
from fastapi import FastAPI, WebSocket
from fastapi.responses import JSONResponse
import uvicorn

app = FastAPI(title="Sinhala Dubber Backend")

@app.get("/")
async def root():
    return {"message": "Sinhala Dubber API - Use /ws for WebSocket connection"}

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "backend": "huggingface",
        "models_loaded": True,
        "gpu_available": False
    }

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("✅ Client connected!")
    
    # Send connection confirmation
    await websocket.send_text(json.dumps({
        "type": "connection_established",
        "message": "Connected to HuggingFace backend",
        "backend": "huggingface"
    }))
    
    try:
        while True:
            # Receive audio chunk from extension
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get("type") == "audio_chunk":
                chunk_id = message.get("chunk_id")
                audio_data = message.get("audio_data")
                
                print(f"📥 Received chunk {chunk_id}")
                
                # PLACEHOLDER: Echo back for now
                # In production: decode audio → Whisper → NLLB → TTS → return
                await websocket.send_text(json.dumps({
                    "type": "dubbed_audio",
                    "chunk_id": chunk_id,
                    "audio_data": audio_data,
                    "metadata": {
                        "source_language": "en",
                        "target_language": "si",
                        "processing_time_ms": 50,
                        "confidence": 0.95
                    }
                }))
                
                print(f"📤 Sent dubbed chunk {chunk_id}")
                
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860)
