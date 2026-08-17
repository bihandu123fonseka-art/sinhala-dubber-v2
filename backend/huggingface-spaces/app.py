"""
Sinhala Dubber - Hugging Face Spaces Backend
FastAPI + WebSocket server for real-time audio dubbing.

Wire protocol (JSON over WebSocket):
  Client -> Server:
    {"type": "audio_chunk", "chunk_id": int, "audio_data": base64(PCM),
     "sample_rate": int, "timestamp": float}
    {"type": "ping"}
    {"type": "get_status"}
    {"type": "disconnect"}
  Server -> Client:
    {"type": "connection_established", "connection_id": str, "models_loaded": bool}
    {"type": "dubbed_audio", "chunk_id": int, "audio_data": base64(Int16 PCM),
     "metadata": {...}}
    {"type": "pong", "timestamp": float}
    {"type": "status_update", ...}
    {"type": "error", "message": str}

Environment overrides:
    DEVICE: cuda | cpu (default: auto-detect)
    MODEL_TIER: full | lite | minimal (default: full)
        lite:    whisper base + nllb distilled-600M
        minimal: whisper base + nllb distilled-600M, music preservation off
    LIVE: "1" = live mode (whisper base + nllb 600M greedy + demucs off)
    TORCH_THREADS: inference threads (default 12)
    LOAD_WHISPER / LOAD_NLLB / LOAD_TTS / LOAD_DEMUCS: "0"/"1" force on/off
    PORT: server port (Hugging Face Spaces sets this to 7860)
"""

import asyncio
import base64
import io
import json
import logging
import os
import sys
import time
import uuid
import wave
from typing import Dict, Optional

import numpy as np
import torch
import uvicorn
import yaml
from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

# Allow imports of the shared package both in dev (../shared) and Docker (/app/shared)
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
for _shared_dir in (
    os.path.join(_BASE_DIR, "..", "shared"),
    os.path.join(_BASE_DIR, "shared"),
):
    if os.path.isdir(_shared_dir) and _shared_dir not in sys.path:
        sys.path.insert(0, _shared_dir)

from models import ModelManager  # noqa: E402
from pipeline import AudioProcessor, PipelineManager  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s"
)
logger = logging.getLogger("sinhala-dubber")

# Use all CPU cores for inference (5600G = 12 threads)
torch.set_num_threads(int(os.getenv("TORCH_THREADS", "12")))

app = FastAPI(title="Sinhala Dubber Backend", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def load_config() -> Dict:
    """Load config.yaml and apply environment overrides."""
    config_path = os.path.join(_BASE_DIR, "config.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    device = os.getenv(
        "DEVICE", "cuda" if torch.cuda.is_available() else "cpu"
    ).lower()
    tier = os.getenv("MODEL_TIER", "full").lower()
    live = os.getenv("LIVE", "0").lower() in ("1", "true", "yes", "on")

    models = config.setdefault("models", {})

    if tier in ("lite", "minimal"):
        models.setdefault("whisper", {})["model_name"] = "base"
        models.setdefault("nllb", {})["model_name"] = "facebook/nllb-200-distilled-600M"
        if tier == "minimal":
            config.setdefault("features", {})["enable_music_preservation"] = False

    if live:
        # Live mode: fast models that can keep pace with the video on CPU.
        models.setdefault("whisper", {})["model_name"] = "base"
        models.setdefault("nllb", {})["model_name"] = "facebook/nllb-200-distilled-600M"
        models.setdefault("nllb", {})["num_beams"] = 1
        models.setdefault("demucs", {})["enabled"] = False

    for section in ("whisper", "nllb", "demucs", "tts"):
        section_config = models.setdefault(section, {})
        section_config.setdefault("device", device)
        forced = os.getenv(f"LOAD_{section.upper()}", "").lower()
        if forced in ("0", "false", "off", "no"):
            section_config["enabled"] = False
        elif forced in ("1", "true", "on", "yes"):
            section_config["enabled"] = True

    config.setdefault("audio", {"sample_rate": 16000, "chunk_duration_ms": 200})
    config.setdefault("features", {})
    return config


CONFIG = load_config()

model_manager = ModelManager(CONFIG)
audio_processor = AudioProcessor(model_manager, CONFIG)
pipeline_manager = PipelineManager()

models_loaded = False
models_loading = True
start_time = time.time()
total_requests = 0
active_connections = 0
_count_lock = asyncio.Lock()


async def load_models_task():
    """Load models in the background so the server is reachable immediately."""
    global models_loaded, models_loading
    try:
        models_loaded = model_manager.load_all()
    except Exception as e:
        logger.error(f"Model loading failed: {e}")
        models_loaded = False
    finally:
        models_loading = False
    logger.info(f"Model loading finished (loaded={models_loaded})")


def decode_audio_pcm(audio_b64: str) -> Optional[np.ndarray]:
    """Decode base64 PCM. Content script sends Int16; legacy clients send float32."""
    try:
        raw = base64.b64decode(audio_b64)
    except Exception as e:
        logger.error(f"Invalid base64 audio: {e}")
        return None

    if not raw:
        return np.zeros(0, dtype=np.float32)

    # float32 samples are always within [-1, 1]; Int16 bytes misinterpreted
    # as float32 almost never satisfy this.
    if len(raw) % 4 == 0:
        as_f32 = np.frombuffer(raw, dtype=np.float32)
        if np.all(np.isfinite(as_f32)) and np.max(np.abs(as_f32)) <= 1.0:
            return as_f32.astype(np.float32)

    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def encode_audio_pcm(audio: np.ndarray) -> str:
    """Encode float32 audio as base64 Int16 PCM (matches the content script)."""
    a = np.asarray(audio, dtype=np.float32)
    a = np.clip(a, -1.0, 1.0)
    pcm = (a * 32767.0).astype(np.int16)
    return base64.b64encode(pcm.tobytes()).decode("ascii")


async def handle_audio_chunk(
    websocket: WebSocket,
    pipeline,
    message: Dict
):
    chunk_id = message.get("chunk_id")
    audio_b64 = message.get("audio_data")

    if audio_b64 is None:
        await websocket.send_text(json.dumps({
            "type": "error",
            "chunk_id": chunk_id,
            "message": "Missing audio_data"
        }))
        return

    audio = decode_audio_pcm(audio_b64)
    if audio is None or audio.size == 0:
        return

    sample_rate = int(message.get("sample_rate") or 16000)

    await pipeline.add_audio_chunk(
        chunk_id=chunk_id,
        audio_data=audio,
        sample_rate=sample_rate,
        metadata={"sample_rate": sample_rate, "timestamp": message.get("timestamp")}
    )

    # Wait for the processed output (the processing loop runs in a separate
    # task, so the result may not be ready the instant we add the chunk).
    timeout = float(
        os.getenv(
            "CHUNK_RESPONSE_TIMEOUT",
            CONFIG.get("server", {}).get("chunk_response_timeout_s", 30)
        )
    )
    deadline = time.time() + timeout
    while time.time() < deadline:
        if pipeline.has_output():
            break
        await asyncio.sleep(0.05)

    # Drain all ready outputs back to the client
    while pipeline.has_output():
        output = await pipeline.get_processed_chunk()
        if output is None:
            break

        meta = output.get("metadata", {})
        out_chunk_id = output.get("chunk_id", chunk_id)
        await websocket.send_text(json.dumps({
            "type": "dubbed_audio",
            "chunk_id": out_chunk_id,
            "audio_data": encode_audio_pcm(output.get("audio")),
            "metadata": {
                "chunk_id": out_chunk_id,
                "timestamp": output.get("timestamp"),
                "source_text": meta.get("transcription", ""),
                "translated_text": meta.get("translation", ""),
                "source_language": meta.get("detected_language", "unknown"),
                "detected_language": meta.get("detected_language", "unknown"),
                "target_language": "si",
                "confidence": meta.get("confidence", 0.0),
                "voice_similarity": meta.get("voice_similarity", 0.0),
                "processing_time_ms": meta.get("processing_time_ms", 0),
                "sample_rate": meta.get("sample_rate", sample_rate),
                "error": meta.get("error", "")
            }
        }))


def build_status_message(connection_id: Optional[str] = None) -> Dict:
    status = {
        "type": "status_update",
        "version": app.version,
        "backend": "huggingface-spaces",
        "models_loaded": models_loaded,
        "models_loading": models_loading,
        "model_status": model_manager.get_status(),
        "active_connections": active_connections,
        "total_requests": total_requests,
        "uptime_seconds": round(time.time() - start_time, 1),
        "gpu": {"available": torch.cuda.is_available()}
    }
    if connection_id:
        pipeline = pipeline_manager.get_pipeline(connection_id)
        if pipeline:
            status["pipeline"] = pipeline.get_statistics()
    return status


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    global active_connections, total_requests
    await websocket.accept()
    connection_id = uuid.uuid4().hex[:8]

    async with _count_lock:
        active_connections += 1
    total_requests += 1

    logger.info(f"Client connected: {connection_id}")

    # One pipeline per connection, sharing the single AudioProcessor
    pipeline = await pipeline_manager.create_pipeline(
        connection_id, audio_processor, CONFIG
    )

    try:
        await websocket.send_text(json.dumps({
            "type": "connection_established",
            "connection_id": connection_id,
            "models_loaded": models_loaded,
            "models_loading": models_loading,
            "backend": "huggingface-spaces",
            "message": "Connected to Sinhala Dubber backend"
        }))

        while True:
            data = await websocket.receive_text()

            try:
                message = json.loads(data)
            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": "Invalid JSON"
                }))
                continue

            total_requests += 1
            msg_type = message.get("type")

            if msg_type == "audio_chunk":
                await handle_audio_chunk(websocket, pipeline, message)
            elif msg_type == "ping":
                await websocket.send_text(json.dumps({
                    "type": "pong",
                    "timestamp": message.get("timestamp", time.time())
                }))
            elif msg_type == "get_status":
                await websocket.send_text(
                    json.dumps(build_status_message(connection_id))
                )
            elif msg_type == "disconnect":
                break
            else:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": f"Unknown message type: {msg_type}"
                }))

    except WebSocketDisconnect:
        logger.info(f"Client disconnected: {connection_id}")
    except Exception as e:
        logger.error(f"WebSocket error ({connection_id}): {e}")
    finally:
        await pipeline_manager.remove_pipeline(connection_id)
        async with _count_lock:
            active_connections -= 1
        logger.info(f"Connection closed: {connection_id}")


@app.get("/")
async def root():
    return {
        "message": "Sinhala Dubber API - Use /ws for WebSocket connection",
        "version": app.version
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "backend": "huggingface-spaces",
        "models_loaded": models_loaded,
        "models_loading": models_loading,
        "active_connections": active_connections,
        "uptime_seconds": round(time.time() - start_time, 1)
    }


# ---------------------------------------------------------------------------
# Pre-Dub mode: full-video batch dubbing via HTTP.
#   POST /dub       multipart "audio" WAV file -> {job_id}
#   GET  /dub/{id}  status JSON, or the dubbed WAV when status == "done"
# ---------------------------------------------------------------------------

_dub_jobs: Dict[str, Dict] = {}
_dub_jobs_lock = asyncio.Lock()
MAX_DUB_JOBS = 5


def decode_wav_bytes(raw: bytes) -> Optional[np.ndarray]:
    """Decode WAV bytes to float32 mono audio (resampled to 16kHz)."""
    try:
        with wave.open(io.BytesIO(raw), "rb") as wf:
            channels = wf.getnchannels()
            width = wf.getsampwidth()
            sr = wf.getframerate()
            n = wf.getnframes()
            if width == 2:
                audio = np.frombuffer(wf.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
            elif width == 4:
                audio = np.frombuffer(wf.readframes(n), dtype=np.int32).astype(np.float32) / 2147483648.0
            else:
                logger.error(f"Unsupported WAV sample width: {width}")
                return None
            if channels > 1:
                audio = audio.reshape(-1, channels).mean(axis=1)
            if sr != 16000:
                audio = audio_processor._resample(audio, sr, 16000)
            return audio.astype(np.float32)
    except Exception as e:
        logger.error(f"WAV decode failed: {e}")
        return None


def encode_wav_bytes(audio: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Encode float32 mono audio to 16-bit PCM WAV bytes."""
    a = np.clip(np.asarray(audio, dtype=np.float32), -1.0, 1.0)
    pcm = (a * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


async def _run_dub_job(job_id: str, audio: np.ndarray):
    """Process a full-video audio track: windowed STT -> translate -> TTS."""
    job = _dub_jobs.get(job_id)
    if not job:
        return

    try:
        # Wait for models to finish loading
        while models_loading:
            await asyncio.sleep(0.5)
        if not models_loaded:
            job["status"] = "error"
            job["error"] = "No models loaded. Check server logs."
            return

        sample_rate = int(CONFIG.get("audio", {}).get("sample_rate", 16000))
        window_seconds = float(CONFIG.get("audio", {}).get("window_seconds", 2.0))
        window_len = int(sample_rate * window_seconds)

        voice_features = None
        outputs = []

        total_windows = max(1, (len(audio) + window_len - 1) // window_len)
        for i in range(0, len(audio), window_len):
            window = audio[i:i + window_len]
            if len(window) < int(sample_rate * 0.4):
                break  # drop trailing <0.4s

            result = await audio_processor.process_chunk(
                audio_data=window,
                sample_rate=sample_rate,
                chunk_id=i // window_len,
                voice_features=voice_features
            )
            if voice_features is None and result.get("voice_features"):
                voice_features = result["voice_features"]

            if result.get("success", False):
                outputs.append(result["dubbed_audio"])
            else:
                outputs.append(window)  # keep original audio on error

            job["progress"] = min(0.99, (i // window_len + 1) / total_windows)
            if i // window_len % 5 == 0:
                logger.info(
                    f"Pre-dub {job_id}: window {i // window_len + 1}/{total_windows} "
                    f"({job['progress'] * 100:.0f}%)"
                )

        if not outputs:
            job["status"] = "error"
            job["error"] = "No audio processed"
            return

        dubbed = np.concatenate(outputs).astype(np.float32)
        job["wav_bytes"] = encode_wav_bytes(dubbed, sample_rate)
        job["duration"] = len(dubbed) / sample_rate
        job["progress"] = 1.0
        job["status"] = "done"
        logger.info(f"Pre-dub {job_id} finished ({job['duration']:.1f}s dubbed audio)")
    except Exception as e:
        logger.error(f"Pre-dub job {job_id} failed: {e}", exc_info=True)
        job["status"] = "error"
        job["error"] = str(e)


@app.post("/dub")
async def create_dub_job(audio: UploadFile = File(...)):
    """Start a pre-dub job from an uploaded WAV file."""
    max_bytes = int(CONFIG.get("security", {}).get("max_audio_size_mb", 200)) * 1024 * 1024
    raw = await audio.read(max_bytes + 1)
    if len(raw) > max_bytes:
        return {"job_id": None, "error": "Audio file too large"}
    if len(raw) < 100:
        return {"job_id": None, "error": "Audio file too small"}

    audio_data = decode_wav_bytes(raw)
    if audio_data is None or len(audio_data) < 1600:
        return {"job_id": None, "error": "Could not decode WAV audio"}

    job_id = uuid.uuid4().hex[:10]
    async with _dub_jobs_lock:
        _dub_jobs[job_id] = {
            "status": "queued",
            "progress": 0.0,
            "error": "",
            "duration": 0.0,
            "wav_bytes": None
        }
        # Keep only the most recent jobs
        if len(_dub_jobs) > MAX_DUB_JOBS:
            oldest = next(iter(_dub_jobs))
            del _dub_jobs[oldest]

    asyncio.create_task(_run_dub_job(job_id, audio_data))
    logger.info(f"Pre-dub job created: {job_id} ({len(audio_data)/16000:.1f}s audio)")
    return {"job_id": job_id, "status": "queued"}


@app.get("/dub/{job_id}")
async def get_dub_job(job_id: str):
    """Poll pre-dub status; returns the dubbed WAV when done."""
    job = _dub_jobs.get(job_id)
    if not job:
        return {"job_id": job_id, "status": "not_found"}

    if job["status"] == "done" and job["wav_bytes"] is not None:
        return Response(
            content=job["wav_bytes"],
            media_type="audio/wav",
            headers={"X-Dub-Duration": f"{job['duration']:.2f}"}
        )

    return {
        "job_id": job_id,
        "status": job["status"],
        "progress": round(job["progress"], 3),
        "error": job["error"]
    }


@app.get("/status")
async def status_endpoint():
    return build_status_message()


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(load_models_task())


@app.on_event("shutdown")
async def shutdown_event():
    await pipeline_manager.stop_all()
    model_manager.unload_all()


if __name__ == "__main__":
    port = int(os.getenv("PORT", CONFIG.get("server", {}).get("port", 7860)))
    host = CONFIG.get("server", {}).get("host", "0.0.0.0")
    logger.info(f"Starting Sinhala Dubber backend on {host}:{port}")
    uvicorn.run(app, host=host, port=port, workers=1, log_level="info")