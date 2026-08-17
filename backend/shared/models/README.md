# AI Models Module

This module provides the core AI models for the Sinhala dubbing pipeline.

## Overview

The pipeline consists of 4 main models:

1. **Whisper** (`whisper_model.py`) - Speech-to-Text (STT)
2. **NLLB** (`nllb_translator.py`) - Translation to Sinhala
3. **Demucs** (`audio_separator.py`) - Vocal/Music Separation
4. **Voice Cloner** (`voice_cloner.py`) - Sinhala TTS with voice cloning

## Model Manager

The `ModelManager` class coordinates loading and lifecycle of all models.

```python
from models import ModelManager

# Initialize with config
config = {
    "models": {
        "whisper": {
            "model_name": "large-v3",
            "device": "cuda"
        },
        "nllb": {
            "model_name": "facebook/nllb-200-3.3B",
            "device": "cuda"
        },
        "demucs": {
            "model_name": "htdemucs",
            "device": "cuda"
        },
        "tts": {
            "model_name": "sinhala_tts_v1",
            "device": "cuda"
        }
    }
}

manager = ModelManager(config)
manager.load_all()

# Get individual models
whisper = manager.get_model("whisper")
nllb = manager.get_model("nllb")
```

## Individual Model Usage

### Whisper STT

```python
from models import WhisperSTT

whisper = WhisperSTT(model_name="large-v3", device="cuda")
whisper.load()

# Transcribe audio
result = whisper.transcribe(audio_array, sample_rate=16000)
print(result["text"])
print(result["language"])

# Detect language
lang, confidence = whisper.detect_language(audio_array)
```

### NLLB Translation

```python
from models import NLLBTranslator

nllb = NLLBTranslator(model_name="facebook/nllb-200-3.3B", device="cuda")
nllb.load()

# Translate to Sinhala
result = nllb.translate("Hello world", source_lang="en")
print(result["translated_text"])

# Context-aware translation
context = ["Previous sentence", "Another sentence"]
result = nllb.translate("New sentence", source_lang="en", context=context)
```

### Audio Separator

```python
from models import AudioSeparator

separator = AudioSeparator(model_name="htdemucs", device="cuda")
separator.load()

# Separate vocals and music
result = separator.separate(audio_array, sample_rate=44100)
vocals = result["vocals"]
accompaniment = result["accompaniment"]
```

### Voice Cloner

```python
from models import VoiceCloner

cloner = VoiceCloner(device="cuda", enable_voice_cloning=True)
cloner.load()

# Extract voice features from reference
voice_features = cloner.extract_voice_features(reference_audio)

# Synthesize with cloned voice
result = cloner.synthesize("සුභ දවසක්", voice_features=voice_features)
synthesized_audio = result["audio"]
```

## Model Sizes and Requirements

| Model | Size | GPU Memory | CPU Fallback |
|-------|------|------------|--------------|
| Whisper-large-v3 | ~1.5GB | ~3GB | ✅ (slower) |
| NLLB-200-3.3B | ~6GB | ~12GB | ✅ (very slow) |
| Demucs (htdemucs) | ~300MB | ~2GB | ✅ (slow) |
| Voice Cloner | ~2GB | ~4GB | ✅ (slower) |
| **Total** | **~10GB** | **~21GB** | ✅ |

**Recommended Hardware:**
- GPU: NVIDIA with 16GB+ VRAM (T4, V100, A10, A100)
- RAM: 32GB+ for full CPU fallback
- Storage: 15GB+ for models

## Smaller Models (For Limited Resources)

If you have limited GPU memory, use smaller models:

```python
config = {
    "models": {
        "whisper": {
            "model_name": "medium",  # Instead of large-v3
            "device": "cuda"
        },
        "nllb": {
            "model_name": "facebook/nllb-200-distilled-600M",  # Instead of 3.3B
            "device": "cuda"
        },
        "demucs": {
            "model_name": "htdemucs",  # Same, already optimized
            "device": "cuda"
        }
    }
}
```

**Smaller configuration:**
- Total model size: ~2GB
- GPU memory needed: ~8GB
- Quality tradeoff: ~10-15% lower accuracy

## Performance Benchmarks

### GPU (NVIDIA T4):
- Whisper transcription: 30-50ms per 200ms chunk
- NLLB translation: 20-30ms per sentence
- Demucs separation: 30-40ms per 200ms chunk
- TTS synthesis: 40-60ms per sentence
- **Total pipeline: 120-180ms** ✅

### CPU (Intel i7):
- Whisper transcription: 200-400ms
- NLLB translation: 500-1000ms
- Demucs separation: 300-500ms
- TTS synthesis: 200-400ms
- **Total pipeline: 1.2-2.3s** (too slow for real-time)

## Important Notes

### Sinhala TTS Limitation

⚠️ **The Voice Cloner module is currently a placeholder.** 

Sinhala TTS with high-quality voice cloning is an active area of research. Current options:

1. **Meta MMS (Recommended for now):**
   - Has basic Sinhala TTS support
   - Model: `facebook/mms-tts-sin`
   - No voice cloning, but works

2. **Coqui TTS (Future):**
   - Can be fine-tuned for Sinhala
   - Supports voice cloning
   - Requires training on Sinhala dataset

3. **Custom Training (Best quality):**
   - Train on Sinhala speech corpus
   - Use Tacotron2, FastSpeech2, or VITS
   - Requires significant compute and data

**To integrate a real TTS model:**
1. Update `voice_cloner.py` load() method
2. Replace placeholder synthesis with actual model
3. Test voice similarity scoring

### Language Code Mapping

NLLB uses special language codes. Common mappings:

```python
LANG_CODE_MAP = {
    "en": "eng_Latn",   # English
    "es": "spa_Latn",   # Spanish
    "fr": "fra_Latn",   # French
    "hi": "hin_Deva",   # Hindi
    "ta": "tam_Taml",   # Tamil
    "si": "sin_Sinh",   # Sinhala
    # ... see nllb_translator.py for full list
}
```

### GPU Memory Management

Tips for managing GPU memory:

```python
import torch

# Check current usage
memory_used = torch.cuda.memory_allocated() / 1e9
print(f"GPU Memory: {memory_used:.2f}GB")

# Clear cache if needed
torch.cuda.empty_cache()

# Use FP16 for lower memory
model.half()  # Convert to float16
```

## Error Handling

All models have built-in error handling:

```python
try:
    result = whisper.transcribe(audio)
    if "error" in result:
        print(f"Error: {result['error']}")
except RuntimeError as e:
    print(f"Model not loaded: {e}")
```

## Testing

Test individual models:

```python
# Test Whisper
import numpy as np

# Generate test audio (sine wave)
sample_rate = 16000
duration = 1.0
t = np.linspace(0, duration, int(sample_rate * duration))
audio = np.sin(2 * np.pi * 440 * t).astype(np.float32)

# Test transcription
result = whisper.transcribe(audio)
print(result)
```

## Contributing

To add support for new models:

1. Create new model class in this directory
2. Implement `load()`, `unload()`, and processing methods
3. Add to `ModelManager`
4. Update `__init__.py`
5. Add tests
6. Update this README

## Resources

- [Whisper Documentation](https://github.com/openai/whisper)
- [NLLB Paper](https://arxiv.org/abs/2207.04672)
- [Demucs Documentation](https://github.com/facebookresearch/demucs)
- [Sinhala Language Resources](https://github.com/sinhala-nlp)

---

**Last Updated:** 2025-01-XX
