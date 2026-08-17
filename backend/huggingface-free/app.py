import gradio as gr
import json
import asyncio
from fastapi import FastAPI, WebSocket
from fastapi.responses import JSONResponse

# Create FastAPI app
app = FastAPI()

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
    
    await websocket.send_text(json.dumps({
        "type": "connection_established",
        "message": "Connected to HuggingFace backend"
    }))
    
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get("type") == "audio_chunk":
                chunk_id = message.get("chunk_id")
                audio_data = message.get("audio_data")
                
                print(f"📥 Chunk {chunk_id}")
                
                # Echo back (placeholder)
                await websocket.send_text(json.dumps({
                    "type": "dubbed_audio",
                    "chunk_id": chunk_id,
                    "audio_data": audio_data,
                    "metadata": {
                        "processing_time_ms": 50,
                        "confidence": 0.95
                    }
                }))
                
                print(f"📤 Sent {chunk_id}")
                
    except Exception as e:
        print(f"❌ Error: {e}")

# Create Gradio interface (required for Gradio SDK)
def process_text(text):
    return f"Backend is running! WebSocket endpoint: /ws\n\nTest: {text}"

with gr.Blocks(title="Sinhala Dubber Backend") as demo:
    gr.Markdown("""
    # 🎙️ Sinhala Dubber Backend
    
    ## Status: ✅ Running
    
    ### WebSocket Endpoint
    Use this URL in your Chrome extension:
    ```
    wss://YOUR-SPACE-NAME.hf.space/ws
    ```
    
    ### Health Check
    ```
    https://YOUR-SPACE-NAME.hf.space/health
    ```
    
    ### How to Use
    1. Copy your WebSocket URL (wss://...)
    2. Open Chrome extension settings
    3. Add backend with this URL
    4. Test connection
    5. Go to YouTube and start dubbing!
    
    ---
    
    This is a placeholder backend that echoes audio back.
    Future versions will add real AI dubbing with Whisper + NLLB + TTS.
    """)
    
    with gr.Row():
        input_text = gr.Textbox(label="Test Input", placeholder="Type something to test...")
        output_text = gr.Textbox(label="Server Response")
    
    test_btn = gr.Button("Test Connection")
    test_btn.click(process_text, inputs=input_text, outputs=output_text)

# Mount FastAPI app to Gradio
demo.launch(app=app)
