"""
Sinhala Dubber - Google Colab Standalone Server
Run this script in Google Colab for free GPU backend
"""

import asyncio
import base64
import json
import logging
import os
import sys
import time
from typing import Dict, Optional, Set

import numpy as np
import torch
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Add shared modules to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'shared'))

# Import AI pipeline
try:
    from models import ModelManager
    from pipeline import AudioProcessor, PipelineManager
    MODELS_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  Shared models not found ({e}), running in fallback mode")
    MODELS_AVAILABLE = False

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Sinhala Dubber - Colab Backend",
    description="Real-time audio dubbing service running on Google Colab",
    version="1.0.0"
)

# CORS configuration (allow all for public ngrok URLs)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global state
class ServerState:
    def __init__(self):
        self.models_loaded = False
        self.active_connections: Set[WebSocket] = set()
        self.connection_count = 0
        self.total_requests = 0
        self.start_time = time.time()
        self.model_manager: Optional[ModelManager] = None
        self.audio_processor: Optional[AudioProcessor] = None
        self.pipeline_manager: Optional[PipelineManager] = None
        self.backend_type = "google-colab"


state = ServerState()


@app.on_event("startup")
async def startup_event():
    """Load models on startup"""
    logger.info("🚀 Starting Sinhala Dubber Colab backend...")

    # Check GPU
    if torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)
        gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1e9
        logger.info(f"✅ GPU: {gpu_name} ({gpu_memory:.1f}GB)")
    else:
        logger.warning("⚠️  No GPU detected - performance will be degraded")

    # Load models if available
    if MODELS_AVAILABLE:
        try:
            logger.info("📦 Loading AI models...")
            # Default config for Colab (CPU-optimized)
            colab_config = {
                "models": {
                    "whisper": {
                        "model_name": "base",
                        "device": "cuda" if torch.cuda.is_available() else "cpu",
                        "compute_type": "float16" if torch.cuda.is_available() else "int8",
                        "engine": "faster"
                    },
                    "nllb": {
                        "model_name": "facebook/nllb-200-distilled-600M",
                        "device": "cuda" if torch.cuda.is_available() else "cpu",
                        "engine": "onnx" if not torch.cuda.is_available() else "torch",
                        "num_beams": 1
                    },
                    "demucs": {
                        "model_name": "htdemucs",
                        "device": "cuda" if torch.cuda.is_available() else "cpu",
                        "enabled": torch.cuda.is_available()
                    },
                    "tts": {
                        "model_name": "tharushaudana/mms-tts-sinhala-custom-vocab-v2",
                        "device": "cuda" if torch.cuda.is_available() else "cpu",
                        "voice_cloning_enabled": True
                    }
                },
                "audio": {
                    "sample_rate": 16000,
                    "chunk_duration_ms": 200,
                    "window_seconds": 2.0
                },
                "features": {
                    "enable_music_preservation": torch.cuda.is_available(),
                    "enable_voice_cloning": True
                }
            }
            state.model_manager = ModelManager(colab_config)
            state.models_loaded = state.model_manager.load_all()

            # Initialize AudioProcessor
            logger.info("⚙️  Initializing AudioProcessor...")
            state.audio_processor = AudioProcessor(state.model_manager, colab_config)

            # Initialize pipeline manager
            logger.info("⚙️  Initializing PipelineManager...")
            state.pipeline_manager = PipelineManager()

            logger.info("✅ All models loaded successfully!")

        except Exception as e:
            logger.error(f"❌ Failed to load models: {e}", exc_info=True)
            state.models_loaded = False
    else:
        logger.warning("⚠️  Running in fallback mode (no models)")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("🛑 Shutting down Colab backend...")

    # Close connections
    for connection in state.active_connections.copy():
        try:
            await connection.close()
        except:
            pass

    # Cleanup pipelines
    if state.pipeline_manager:
        await state.pipeline_manager.stop_all()

    # Cleanup models
    if state.model_manager:
        state.model_manager.unload_all()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy" if state.models_loaded else "initializing",
        "models_loaded": state.models_loaded,
        "active_connections": len(state.active_connections),
        "gpu_available": torch.cuda.is_available(),
        "backend": state.backend_type,
        "uptime_seconds": time.time() - state.start_time
    }


@app.get("/status")
async def get_status():
    """Detailed status endpoint"""
    gpu_info = {}
    if torch.cuda.is_available():
        gpu_info = {
            "name": torch.cuda.get_device_name(0),
            "memory_total_gb": torch.cuda.get_device_properties(0).total_memory / 1e9,
            "memory_allocated_gb": torch.cuda.memory_allocated(0) / 1e9,
            "memory_reserved_gb": torch.cuda.memory_reserved(0) / 1e9,
        }
    
    pipeline_stats = None
    if state.pipeline_manager:
        pipeline_stats = state.pipeline_manager.get_statistics()
    
    return {
        "version": "1.0.0",
        "backend": state.backend_type,
        "models_loaded": state.models_loaded,
        "active_connections": len(state.active_connections),
        "total_requests": state.total_requests,
        "uptime_seconds": time.time() - state.start_time,
        "gpu_info": gpu_info,
        "pipeline_stats": pipeline_stats
    }


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Sinhala Dubber - Colab Backend",
        "version": "1.0.0",
        "status": "running",
        "models_loaded": state.models_loaded,
        "backend": state.backend_type,
        "endpoints": {
            "websocket": "/ws",
            "health": "/health",
            "status": "/status",
            "docs": "/docs"
        }
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time audio processing"""
    await websocket.accept()
    state.active_connections.add(websocket)
    state.connection_count += 1
    connection_id = state.connection_count

    logger.info(f"🔌 Connection #{connection_id} established (Total: {len(state.active_connections)})")

    # Create pipeline (async)
    pipeline = None
    if state.pipeline_manager and state.models_loaded:
        try:
            pipeline = await state.pipeline_manager.create_pipeline(
                f"colab_conn_{connection_id}",
                state.audio_processor,
                {}
            )
            logger.info(f"⚙️  Created pipeline for connection #{connection_id}")
        except Exception as e:
            logger.error(f"Failed to create pipeline: {e}")

    # Send connection confirmation
    await websocket.send_json({
        "type": "connection_established",
        "connection_id": connection_id,
        "pipeline_id": f"colab_conn_{connection_id}",
        "models_loaded": state.models_loaded,
        "backend": state.backend_type,
        "message": "Connected to Colab backend"
    })

    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            message_type = message.get("type")

            if message_type == "ping":
                await websocket.send_json({"type": "pong", "timestamp": time.time()})

            elif message_type == "audio_chunk":
                state.total_requests += 1
                await process_audio_chunk(websocket, message, connection_id, pipeline)

            elif message_type == "get_status":
                pipeline_stats = None
                if pipeline:
                    pipeline_stats = pipeline.get_statistics()

                await websocket.send_json({
                    "type": "status_update",
                    "models_loaded": state.models_loaded,
                    "active_connections": len(state.active_connections),
                    "connection_id": connection_id,
                    "pipeline_stats": pipeline_stats,
                    "backend": state.backend_type
                })

    except WebSocketDisconnect:
        logger.info(f"🔌 Connection #{connection_id} disconnected")

    except Exception as e:
        logger.error(f"Error in connection #{connection_id}: {e}")

    finally:
        if pipeline and state.pipeline_manager:
            await state.pipeline_manager.remove_pipeline(f"colab_conn_{connection_id}")
        state.active_connections.discard(websocket)
        logger.info(f"👋 Connection #{connection_id} closed (Remaining: {len(state.active_connections)})")


async def process_audio_chunk(
    websocket: WebSocket,
    message: Dict,
    connection_id: int,
    pipeline
):
    """Process audio chunk through AI pipeline"""
    start_time = time.time()

    try:
        chunk_id = message.get("chunk_id")
        audio_data_b64 = message.get("audio_data")
        sample_rate = message.get("sample_rate", 16000)
        timestamp = message.get("timestamp")

        # Decode audio
        audio_bytes = base64.b64decode(audio_data_b64)
        audio_array = np.frombuffer(audio_bytes, dtype=np.float32)

        if pipeline:
            # Add to pipeline (async)
            await pipeline.add_audio_chunk(
                chunk_id=chunk_id,
                audio_data=audio_array,
                sample_rate=sample_rate,
                metadata={"timestamp": timestamp}
            )

            # Get output
            while pipeline.has_output():
                output = await pipeline.get_processed_chunk()
                if output:
                    processed_audio = output.get("audio")
                    metadata = output.get("metadata", {})

                    # Encode
                    processed_bytes = processed_audio.tobytes()
                    processed_b64 = base64.b64encode(processed_bytes).decode('utf-8')

                    # Add timing
                    processing_time_ms = (time.time() - start_time) * 1000
                    metadata["processing_time_ms"] = round(processing_time_ms, 2)
                    metadata["backend"] = state.backend_type

                    await websocket.send_json({
                        "type": "dubbed_audio",
                        "chunk_id": output.get("chunk_id", chunk_id),
                        "audio_data": processed_b64,
                        "metadata": metadata
                    })

                    logger.debug(f"✅ Processed chunk #{chunk_id} in {processing_time_ms:.0f}ms")
                else:
                    logger.debug(f"⏳ Chunk #{chunk_id} buffering...")
        else:
            # Fallback: return original audio
            logger.warning("⚠️  No pipeline available, returning original audio")

            processing_time_ms = (time.time() - start_time) * 1000

            await websocket.send_json({
                "type": "dubbed_audio",
                "chunk_id": chunk_id,
                "audio_data": audio_data_b64,
                "metadata": {
                    "fallback": True,
                    "backend": state.backend_type,
                    "processing_time_ms": round(processing_time_ms, 2),
                    "message": "Pipeline not available"
                }
            })

    except Exception as e:
        logger.error(f"Error processing chunk: {e}", exc_info=True)
        await websocket.send_json({
            "type": "error",
            "chunk_id": chunk_id,
            "message": str(e)
        })


# Main entry point
if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("PORT", 8000))
    host = os.getenv("HOST", "0.0.0.0")
    
    logger.info(f"🚀 Starting server on {host}:{port}")
    logger.info(f"📚 API docs: http://{host}:{port}/docs")
    
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info",
        access_log=True
    )
