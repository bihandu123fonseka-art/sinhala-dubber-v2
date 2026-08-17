# Architecture Documentation

## System Overview

The Sinhala Dubbing System is a distributed application consisting of:
1. **Chrome Extension** (Frontend) - Captures audio and manages user interface
2. **Backend Servers** (Cloud/Local) - Processes audio through AI pipeline
3. **Smart Routing Layer** - Manages backend selection and failover

## High-Level Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                        Chrome Extension                          │
│                                                                  │
│  ┌─────────────┐   ┌──────────────┐   ┌────────────────────┐  │
│  │   Popup UI  │   │  Content     │   │   Background       │  │
│  │   (React)   │   │  Script      │   │   Service Worker   │  │
│  └─────────────┘   └──────────────┘   └────────────────────┘  │
│         │                  │                     │              │
│         └──────────────────┴─────────────────────┘              │
│                            │                                     │
│                    ┌───────▼────────┐                           │
│                    │ WebSocket      │                           │
│                    │ Manager        │                           │
│                    └───────┬────────┘                           │
└────────────────────────────┼──────────────────────────────────┘
                             │
                   ┌─────────▼─────────┐
                   │  Backend Registry  │
                   │  & Health Monitor  │
                   └─────────┬─────────┘
                             │
          ┌──────────────────┼──────────────────┐
          │                  │                  │
    ┌─────▼──────┐   ┌──────▼──────┐   ┌──────▼──────┐
    │ HF Spaces  │   │   Colab     │   │   Local     │
    │   Server   │   │   Server    │   │   Server    │
    └─────┬──────┘   └──────┬──────┘   └──────┬──────┘
          │                  │                  │
          └──────────────────┴──────────────────┘
                             │
              ┌──────────────▼───────────────┐
              │   Audio Processing Pipeline  │
              │                              │
              │  ┌────────────────────────┐ │
              │  │ 1. Audio Buffer        │ │
              │  │ 2. Demucs (Separation) │ │
              │  │ 3. Whisper (STT)       │ │
              │  │ 4. NLLB (Translation)  │ │
              │  │ 5. OpenVoice (TTS)     │ │
              │  │ 6. Voice Matching      │ │
              │  │ 7. Audio Mixer         │ │
              │  └────────────────────────┘ │
              └──────────────────────────────┘
```

## Component Details

### 1. Chrome Extension

#### 1.1 Content Script
- **Purpose**: Captures YouTube audio and injects dubbed audio
- **Technologies**: Web Audio API, Chrome Tab Capture API
- **Responsibilities**:
  - Capture audio from YouTube video element
  - Chunk audio into 200ms segments
  - Send chunks to background script via messaging
  - Receive dubbed audio and inject into YouTube player
  - Synchronize audio with video playback

#### 1.2 Background Service Worker
- **Purpose**: Manages WebSocket connections and backend communication
- **Technologies**: Service Workers API, WebSocket
- **Responsibilities**:
  - Maintain WebSocket connection to backend
  - Handle backend selection and failover
  - Monitor connection health
  - Manage audio streaming pipeline
  - Cache translations and common phrases

#### 1.3 Popup UI
- **Purpose**: User interface for control and status
- **Technologies**: HTML, CSS, JavaScript (vanilla or React)
- **Responsibilities**:
  - Display real-time pipeline status
  - Show detected language and translation
  - Display backend info and latency
  - Toggle dubbing on/off
  - Show waveforms and audio levels

#### 1.4 Options Page
- **Purpose**: Settings and configuration
- **Responsibilities**:
  - Backend selection and management
  - Quality mode selection
  - Audio mixing controls
  - Voice cloning intensity
  - Keyboard shortcuts

### 2. Backend Server Architecture

#### 2.1 FastAPI Server
```python
# Server structure
app = FastAPI()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Handle real-time audio streaming"""
    
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    
@app.get("/status")
async def get_status():
    """Get server status and metrics"""
```

#### 2.2 Audio Processing Pipeline

**Pipeline Flow:**
```
Input Audio (200ms chunk)
    ↓
[1] Audio Preprocessing
    - Convert to mono
    - Resample to 16kHz
    - Normalize volume
    ↓
[2] Demucs: Vocal Separation
    - Separate vocals from music
    - Output: vocals, background
    - Time: ~30-40ms
    ↓
[3] Whisper: Speech-to-Text
    - Transcribe vocals
    - Detect source language
    - Time: ~30-50ms
    ↓
[4] NLLB: Translation
    - Translate to Sinhala
    - Context-aware (sentence buffering)
    - Time: ~20-30ms
    ↓
[5] OpenVoice: Voice Cloning TTS
    - Generate Sinhala speech
    - Clone original voice characteristics
    - Time: ~40-60ms
    ↓
[6] Voice Matching
    - Extract prosody from original
    - Apply to TTS output
    - Match pitch, tempo, energy
    - Time: ~20-30ms
    ↓
[7] Audio Mixer
    - Mix dubbed vocals with original music
    - Volume normalization
    - Time: ~10ms
    ↓
Output Audio (dubbed)
```

**Total Latency: 180-240ms** (GPU accelerated)

#### 2.3 Model Loading and Caching

```python
class ModelManager:
    def __init__(self):
        self.models = {
            'demucs': None,
            'whisper': None,
            'nllb': None,
            'openvoice': None
        }
        
    async def load_models(self, device='cuda'):
        """Load all models into GPU memory"""
        
    async def unload_models(self):
        """Free GPU memory"""
        
    def get_model(self, name: str):
        """Retrieve loaded model"""
```

#### 2.4 Caching Strategy

**Redis Cache Structure:**
```
translation:{source_lang}:{text_hash} → sinhala_translation
voice_features:{audio_hash} → prosody_features
phrase_cache:{phrase} → sinhala_translation
```

**Cache Hit Rate Target: >40%**

### 3. Backend Selection and Failover

#### 3.1 Backend Registry
```javascript
const BACKENDS = [
    {
        name: 'HF Spaces',
        url: 'wss://huggingface.co/spaces/...',
        priority: 1,
        quotaLimit: null, // unlimited
        healthCheck: '/health'
    },
    {
        name: 'Google Colab',
        url: 'wss://ngrok-url.ngrok.io/ws',
        priority: 2,
        quotaLimit: 43200000, // 12 hours in ms
        healthCheck: '/health'
    },
    {
        name: 'Local Server',
        url: 'ws://localhost:8000/ws',
        priority: 3,
        quotaLimit: null,
        healthCheck: '/health'
    }
];
```

#### 3.2 Health Monitoring
```javascript
class BackendHealthMonitor {
    async checkHealth(backend) {
        // Ping backend every 30 seconds
        // Measure latency
        // Check GPU availability
        // Monitor queue length
    }
    
    async selectBestBackend() {
        // Choose healthy backend with lowest latency
        // Respect priority order
        // Consider quota limits
    }
    
    async handleFailover(failedBackend) {
        // Log failure
        // Switch to next available backend
        // Notify user
        // Retry failed backend after cooldown
    }
}
```

### 4. Data Flow

#### 4.1 Real-time Audio Streaming

```
User plays YouTube video
    ↓
Content Script captures audio (Tab Capture API)
    ↓
Audio chunked into 200ms segments
    ↓
Chunks sent to Background Worker via messaging
    ↓
Background Worker sends chunks to Backend via WebSocket
    ↓
Backend processes through AI pipeline
    ↓
Dubbed audio returned via WebSocket
    ↓
Background Worker forwards to Content Script
    ↓
Content Script injects dubbed audio into YouTube player
    ↓
User hears Sinhala dubbing in real-time
```

#### 4.2 WebSocket Protocol

**Client → Server:**
```json
{
    "type": "audio_chunk",
    "chunk_id": 12345,
    "audio_data": "base64_encoded_audio",
    "sample_rate": 16000,
    "timestamp": 1234567890
}
```

**Server → Client:**
```json
{
    "type": "dubbed_audio",
    "chunk_id": 12345,
    "audio_data": "base64_encoded_audio",
    "metadata": {
        "source_text": "Hello world",
        "translated_text": "හෙලෝ වර්ල්ඩ්",
        "detected_language": "en",
        "processing_time_ms": 180,
        "voice_similarity": 0.87
    }
}
```

### 5. Performance Optimization

#### 5.1 GPU Memory Management
- Keep all models loaded in GPU memory
- Use FP16 precision for faster inference
- Batch multiple requests when possible
- Clear cache periodically to prevent OOM

#### 5.2 Network Optimization
- WebSocket for low-latency bidirectional communication
- Audio compression before transmission
- Delta encoding for similar chunks
- Adaptive bitrate based on network conditions

#### 5.3 Client-side Optimization
- Pre-buffer 2-3 seconds of audio
- Predictive loading (anticipate next chunks)
- Progressive model download for browser fallback
- IndexedDB for phrase cache

### 6. Security Considerations

#### 6.1 Authentication (Optional for private deployments)
- JWT tokens for backend authentication
- Rate limiting per user
- API key validation

#### 6.2 Privacy
- No audio storage on server (processed in-memory)
- Optional analytics (opt-in only)
- No third-party tracking
- Local processing option available

#### 6.3 CORS Configuration
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["chrome-extension://*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 7. Deployment Architecture

#### 7.1 Hugging Face Spaces Deployment
- Docker container with GPU support
- Zero GPU allocation (free tier)
- Automatic scaling
- Public WebSocket endpoint

#### 7.2 Google Colab Deployment
- Jupyter notebook with ngrok tunnel
- Manual restart every 12 hours
- Free T4 GPU
- Personal deployment per user

#### 7.3 Local Server Deployment
- Standalone Python application
- Optional GUI for status
- PyInstaller for executables
- Supports CPU and GPU

### 8. Monitoring and Logging

#### 8.1 Metrics to Track
- Audio processing latency
- Translation accuracy
- Voice similarity score
- Cache hit rate
- Backend availability
- Error rates
- User count (optional)

#### 8.2 Logging Strategy
```python
import logging

logger = logging.getLogger('sinhala_dubber')
logger.setLevel(logging.INFO)

# Log critical events:
# - Model loading/unloading
# - WebSocket connections/disconnections
# - Processing errors
# - Performance warnings
```

### 9. Scalability

#### 9.1 Horizontal Scaling
- Deploy multiple HF Spaces instances
- Load balance across instances
- Sticky sessions for WebSocket connections

#### 9.2 Vertical Scaling
- Use larger GPU instances (A100 vs T4)
- Increase batch size
- Optimize model quantization

### 10. Future Enhancements

- [ ] Support for more target languages
- [ ] Real-time captions alongside dubbing
- [ ] Video dubbing (lip-sync)
- [ ] Multiple voice profiles
- [ ] Emotion preservation
- [ ] Singing voice dubbing
- [ ] Browser extension for other browsers (Firefox, Edge)
- [ ] Mobile app (Android/iOS)

---

**Last Updated:** 2025-01-XX
**Version:** 1.0.0
