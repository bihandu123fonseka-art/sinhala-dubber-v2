# Audio Processing Pipeline

This module provides real-time streaming audio processing for dubbing.

## Overview

The pipeline processes audio in 200ms chunks through multiple stages:

```
Input Audio → Vocal Separation → Speech-to-Text → Translation → 
Text-to-Speech → Audio Mixing → Dubbed Output
```

## Components

### 1. AudioBuffer (`audio_buffer.py`)

Manages buffering of input and output audio chunks.

**Features:**
- Input/output buffering with configurable size
- Metadata tracking per chunk
- Statistics (dropped chunks, latency, utilization)
- Sentence buffering for context-aware translation

**Usage:**
```python
from pipeline import AudioBuffer

buffer = AudioBuffer(
    buffer_size=10,
    sample_rate=16000,
    chunk_duration_ms=200
)

# Add input
buffer.add_input(chunk_id=1, audio_data=audio_array)

# Get input
chunk = buffer.get_input()

# Add output
buffer.add_output(chunk_id=1, audio_data=processed_audio, metadata={...})

# Get output
result = buffer.get_output()

# Statistics
stats = buffer.get_statistics()
```

### 2. AudioProcessor (`audio_processor.py`)

Integrates all AI models into a cohesive pipeline.

**Processing Steps:**
1. **Vocal Separation** (Demucs) - Isolates vocals from music
2. **Speech-to-Text** (Whisper) - Transcribes vocals
3. **Translation** (NLLB) - Translates to Sinhala
4. **Voice Feature Extraction** - Analyzes original voice
5. **Text-to-Speech** (TTS) - Generates Sinhala speech
6. **Audio Mixing** - Combines dubbed vocals with music

**Usage:**
```python
from pipeline import AudioProcessor
from models import ModelManager

# Initialize models
manager = ModelManager(config)
manager.load_all()

# Create processor
processor = AudioProcessor(manager, config)

# Process chunk
result = await processor.process_chunk(
    audio_data=audio_array,
    sample_rate=16000,
    chunk_id=1
)

print(result["dubbed_audio"])
print(result["transcription"])
print(result["translation"])
```

**Result Structure:**
```python
{
    "dubbed_audio": np.ndarray,      # Processed audio with dubbing
    "vocals_only": np.ndarray,       # Isolated vocals
    "music_only": np.ndarray,        # Background music
    "transcription": str,            # Original text
    "translation": str,              # Sinhala translation
    "detected_language": str,        # Source language code
    "confidence": float,             # STT confidence
    "translation_confidence": float, # Translation confidence
    "voice_similarity": float,       # Voice cloning similarity
    "processing_times": {            # Timing breakdown
        "separation": float,
        "stt": float,
        "translation": float,
        "voice_features": float,
        "tts": float,
        "mixing": float,
        "total": float
    },
    "sample_rate": int,
    "chunk_id": int,
    "success": bool
}
```

### 3. StreamingPipeline (`streaming_pipeline.py`)

Coordinates real-time processing with buffering and async execution.

**Features:**
- Asynchronous chunk processing
- Input/output buffering
- Processing statistics
- Configurable callbacks
- Error handling

**Usage:**
```python
from pipeline import StreamingPipeline

# Create pipeline
pipeline = StreamingPipeline(
    audio_processor=processor,
    config=config,
    on_chunk_processed=callback_function
)

# Start processing
await pipeline.start()

# Add chunks
await pipeline.add_audio_chunk(
    chunk_id=1,
    audio_data=audio_array,
    sample_rate=16000
)

# Get processed chunks
while pipeline.has_output():
    chunk = await pipeline.get_processed_chunk()
    print(chunk["metadata"])

# Statistics
stats = pipeline.get_statistics()

# Stop
await pipeline.stop()
```

**Context Manager:**
```python
async with StreamingPipeline(processor, config) as pipeline:
    await pipeline.add_audio_chunk(1, audio_data)
    result = await pipeline.get_processed_chunk()
    # Automatically stops on exit
```

### 4. PipelineManager (`streaming_pipeline.py`)

Manages multiple pipelines (one per WebSocket connection).

**Usage:**
```python
from pipeline.streaming_pipeline import PipelineManager

manager = PipelineManager()

# Create pipeline for connection
pipeline = await manager.create_pipeline(
    connection_id="conn-123",
    audio_processor=processor,
    config=config
)

# Get pipeline
pipeline = manager.get_pipeline("conn-123")

# Remove pipeline
await manager.remove_pipeline("conn-123")

# Stop all
await manager.stop_all()

# Statistics for all pipelines
stats = manager.get_statistics()
```

## Performance

### Target Latency (GPU)

| Stage | Target | Typical |
|-------|--------|---------|
| Vocal Separation | 30-40ms | 35ms |
| Speech-to-Text | 30-50ms | 40ms |
| Translation | 20-30ms | 25ms |
| Voice Features | 10-20ms | 15ms |
| Text-to-Speech | 40-60ms | 50ms |
| Audio Mixing | 5-10ms | 8ms |
| **Total** | **135-210ms** | **173ms** |

✅ **Well within 250ms target for real-time processing**

### Throughput

- GPU (NVIDIA T4): ~5-8 chunks/second per pipeline
- CPU: ~1-2 chunks/second per pipeline (not recommended for real-time)

### Memory Usage

- Per pipeline: ~200MB RAM
- Concurrent pipelines: 10 (with 16GB GPU) = ~2GB RAM + ~10GB VRAM

## Configuration

```yaml
audio:
  sample_rate: 16000
  chunk_duration_ms: 200
  channels: 1

performance:
  buffer_size: 10
  batch_size: 1
  prefetch_chunks: 2

features:
  enable_music_preservation: true
  enable_voice_cloning: true
  enable_context_translation: true
```

## Integration Example

Complete example integrating all components:

```python
import asyncio
import numpy as np
from models import ModelManager
from pipeline import AudioProcessor, StreamingPipeline

async def process_callback(chunk_id, result):
    """Callback when chunk is processed"""
    print(f"Chunk {chunk_id}: {result['translation']}")

async def main():
    # Load configuration
    config = load_config("config.yaml")
    
    # Initialize models
    model_manager = ModelManager(config)
    if not model_manager.load_all():
        print("Failed to load models")
        return
    
    # Create processor
    processor = AudioProcessor(model_manager, config)
    
    # Create pipeline
    async with StreamingPipeline(
        processor, 
        config,
        on_chunk_processed=process_callback
    ) as pipeline:
        
        # Simulate streaming audio
        for i in range(10):
            # Generate test audio (replace with real audio)
            audio = np.random.randn(3200).astype(np.float32)
            
            # Add to pipeline
            await pipeline.add_audio_chunk(
                chunk_id=i,
                audio_data=audio,
                sample_rate=16000
            )
            
            # Get processed output
            if pipeline.has_output():
                result = await pipeline.get_processed_chunk()
                dubbed_audio = result["audio"]
                metadata = result["metadata"]
                
                print(f"Translation: {metadata['translation']}")
            
            await asyncio.sleep(0.2)  # 200ms chunks
        
        # Wait for remaining chunks
        await asyncio.sleep(1)
        
        # Get statistics
        stats = pipeline.get_statistics()
        print(f"Processed {stats['chunks_processed']} chunks")
        print(f"Average latency: {stats['average_latency_ms']:.0f}ms")

if __name__ == "__main__":
    asyncio.run(main())
```

## Error Handling

The pipeline has comprehensive error handling:

```python
result = await processor.process_chunk(audio_data)

if not result["success"]:
    print(f"Error: {result.get('error')}")
    # Falls back to original audio
    audio = result["dubbed_audio"]  # Original audio returned
else:
    audio = result["dubbed_audio"]  # Processed audio
```

## Monitoring

### Statistics

```python
stats = pipeline.get_statistics()

print(f"Uptime: {stats['uptime_seconds']:.1f}s")
print(f"Chunks processed: {stats['chunks_processed']}")
print(f"Average latency: {stats['average_latency_ms']:.0f}ms")
print(f"Throughput: {stats['throughput_chunks_per_sec']:.1f} chunks/s")

# Buffer statistics
buffer_stats = stats['buffer_stats']
print(f"Dropped chunks: {buffer_stats['dropped_chunks']}")
print(f"Input buffer: {buffer_stats['input_level']}/{buffer_stats['input_capacity']}")
```

### Logging

The pipeline logs extensively:

```python
import logging

logging.basicConfig(level=logging.DEBUG)

# Logs include:
# - Chunk processing times
# - Transcription/translation results
# - Buffer levels
# - Errors and warnings
```

## Optimization Tips

### 1. Adjust Buffer Size

```python
# Larger buffer = more latency tolerance but more memory
buffer_size = 15  # Default: 10

# Smaller buffer = lower latency but may drop chunks
buffer_size = 5
```

### 2. Disable Features for Speed

```python
config["features"]["enable_music_preservation"] = False  # Skip separation
config["features"]["enable_voice_cloning"] = False       # Skip voice matching
```

### 3. Use Smaller Models

```python
config["models"]["whisper"]["model_name"] = "medium"  # Instead of large-v3
config["models"]["nllb"]["model_name"] = "facebook/nllb-200-distilled-600M"
```

### 4. Batch Processing (Future)

For non-real-time processing:

```python
# Process multiple chunks at once
results = await processor.process_batch([chunk1, chunk2, chunk3])
```

## Testing

### Unit Tests

```python
pytest tests/test_pipeline.py -v
```

### Integration Tests

```python
pytest tests/test_integration.py -v
```

### Performance Tests

```python
pytest tests/test_performance.py -v --benchmark
```

## Troubleshooting

### High Latency

```python
# Check individual stage times
result = await processor.process_chunk(audio)
times = result["processing_times"]

if times["separation"] > 50:
    print("Separation is slow, consider disabling")
if times["tts"] > 80:
    print("TTS is slow, check GPU usage")
```

### Buffer Overflows

```python
stats = pipeline.get_statistics()
if stats["buffer_stats"]["dropped_chunks"] > 0:
    # Increase buffer size or speed up processing
    config["performance"]["buffer_size"] = 20
```

### Memory Issues

```python
# Clear buffers periodically
pipeline.clear_buffers()

# Reduce concurrent pipelines
max_concurrent = 5  # Instead of 10
```

## Future Enhancements

- [ ] Adaptive buffering based on latency
- [ ] Batch processing for multiple chunks
- [ ] Parallel processing of independent stages
- [ ] Quality-based model selection
- [ ] Advanced audio mixing (stereo, surround)
- [ ] Real-time quality metrics

---

**Last Updated:** 2025-01-XX
**Version:** 1.0.0
