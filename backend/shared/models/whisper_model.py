"""
Whisper Speech-to-Text Model
Handles multilingual speech recognition with automatic language detection
"""

import logging
import time
from typing import Dict, Optional, Tuple

import numpy as np
import torch

logger = logging.getLogger(__name__)


class WhisperSTT:
    """
    Whisper Speech-to-Text wrapper for multilingual transcription

    Supports two backends:
    - "faster": faster-whisper (CTranslate2, INT8 on CPU) - 4-6x faster,
      preferred for live/CPU use.
    - "torch": openai-whisper (fallback).
    """

    def __init__(
        self,
        model_name: str = "large-v3",
        device: str = "cuda",
        compute_type: str = "float16",
        language: Optional[str] = None,
        engine: str = "faster"
    ):
        """
        Initialize Whisper model

        Args:
            model_name: Model size (tiny, base, small, medium, large, large-v2, large-v3)
            device: Device to use (cuda or cpu)
            compute_type: Computation precision (float16, float32, int8)
            language: Force specific language (None for auto-detection)
            engine: Inference engine ("faster" for faster-whisper, "torch" for openai-whisper)
        """
        self.model_name = model_name
        self.device = device
        self.compute_type = compute_type
        self.force_language = language
        self.engine = engine
        self.model = None
        self.faster_model = None
        self.loaded = False

        logger.info(f"Initializing Whisper model: {model_name} (engine={engine})")

    def load(self) -> bool:
        """
        Load the Whisper model into memory

        Returns:
            True if successful, False otherwise
        """
        try:
            start_time = time.time()
            logger.info(f"Loading Whisper model '{self.model_name}' on {self.device}...")

            # Check device availability
            if self.device == "cuda" and not torch.cuda.is_available():
                logger.warning("CUDA not available, falling back to CPU")
                self.device = "cpu"

            # Prefer faster-whisper: it is several times faster on CPU
            if self.engine == "faster":
                try:
                    from faster_whisper import WhisperModel as FasterWhisperModel

                    compute_type = self.compute_type
                    if compute_type == "float16" and self.device == "cpu":
                        compute_type = "int8"

                    self.faster_model = FasterWhisperModel(
                        self.model_name,
                        device="cpu" if self.device == "cpu" else self.device,
                        compute_type=compute_type,
                        download_root=None
                    )
                    self.loaded = True
                    load_time = time.time() - start_time
                    logger.info(f"✅ faster-whisper model loaded in {load_time:.2f}s")
                    return True
                except Exception as e:
                    logger.warning(f"faster-whisper load failed ({e}), falling back to openai-whisper")

            # Fallback: openai-whisper
            import whisper
            from whisper import Whisper

            self.model = whisper.load_model(
                self.model_name,
                device=self.device,
                download_root=None  # Use default cache
            )

            # Set compute type for optimization
            if self.compute_type == "float16" and self.device == "cuda":
                self.model = self.model.half()

            self.loaded = True
            load_time = time.time() - start_time

            logger.info(f"✅ Whisper model loaded in {load_time:.2f}s")

            # Log model info
            if self.device == "cuda":
                memory_used = torch.cuda.memory_allocated() / 1e9
                logger.info(f"GPU memory used: {memory_used:.2f}GB")

            return True

        except Exception as e:
            logger.error(f"❌ Failed to load Whisper model: {e}")
            self.loaded = False
            return False
    
    def transcribe(
        self,
        audio: np.ndarray,
        sample_rate: int = 16000,
        language: Optional[str] = None
    ) -> Dict:
        """
        Transcribe audio to text
        
        Args:
            audio: Audio data as numpy array (float32, mono)
            sample_rate: Sample rate of audio (will be resampled to 16kHz if needed)
            language: Override language detection (e.g., 'en', 'es', 'hi')
        
        Returns:
            Dictionary with:
            - text: Transcribed text
            - language: Detected or forced language
            - segments: List of segments with timestamps
            - confidence: Average confidence score
        """
        if not self.loaded or (self.model is None and self.faster_model is None):
            raise RuntimeError("Model not loaded. Call load() first.")

        start_time = time.time()

        try:
            # Ensure audio is float32 and mono
            if audio.dtype != np.float32:
                audio = audio.astype(np.float32)

            # Resample if needed (Whisper expects 16kHz)
            if sample_rate != 16000:
                from scipy import signal
                num_samples = int(len(audio) * 16000 / sample_rate)
                audio = signal.resample(audio, num_samples)

            # Normalize audio
            audio = audio / np.abs(audio).max() if np.abs(audio).max() > 0 else audio

            # Determine language
            use_language = language or self.force_language

            if self.faster_model is not None:
                segments, info = self.faster_model.transcribe(
                    audio,
                    language=use_language,
                    beam_size=1,
                    vad_filter=False
                )
                text_parts = []
                confidences = []
                for segment in segments:
                    text_parts.append(segment.text)
                    confidences.append(float(segment.avg_logprob))
                text = "".join(text_parts).strip()
                detected_language = getattr(info, "language", "unknown")
                confidence = float(np.mean(confidences)) if confidences else 0.8
                confidence = max(0.0, min(1.0, (confidence + 1.0) / 2.0))
            else:
                # Transcribe options
                options = {
                    "language": use_language,
                    "task": "transcribe",
                    "verbose": False,
                    "fp16": self.compute_type == "float16" and self.device == "cuda"
                }

                # Perform transcription
                result = self.model.transcribe(audio, **options)

                text = result.get("text", "").strip()
                detected_language = result.get("language", "unknown")

                # Calculate average confidence
                confidence = 0.0
                if "segments" in result and result["segments"]:
                    confidences = []
                    for segment in result["segments"]:
                        # Whisper doesn't provide confidence directly,
                        # we use a heuristic based on no_speech_prob
                        if "no_speech_prob" in segment:
                            confidences.append(1.0 - segment["no_speech_prob"])
                        else:
                            confidences.append(0.8)  # Default confidence
                    confidence = np.mean(confidences) if confidences else 0.8

            processing_time = time.time() - start_time

            logger.debug(
                f"Transcribed {len(audio)/16000:.2f}s audio in {processing_time:.3f}s "
                f"({detected_language})"
            )

            return {
                "text": text,
                "language": detected_language,
                "segments": [],
                "confidence": confidence,
                "processing_time": processing_time
            }
            
        except Exception as e:
            logger.error(f"❌ Transcription error: {e}")
            return {
                "text": "",
                "language": "unknown",
                "segments": [],
                "confidence": 0.0,
                "error": str(e)
            }
    
    def detect_language(self, audio: np.ndarray, sample_rate: int = 16000) -> Tuple[str, float]:
        """
        Detect language of audio
        
        Args:
            audio: Audio data as numpy array
            sample_rate: Sample rate of audio
        
        Returns:
            Tuple of (language_code, confidence)
        """
        if not self.loaded or self.model is None:
            raise RuntimeError("Model not loaded. Call load() first.")
        
        try:
            # Ensure audio is float32
            if audio.dtype != np.float32:
                audio = audio.astype(np.float32)
            
            # Resample if needed
            if sample_rate != 16000:
                from scipy import signal
                num_samples = int(len(audio) * 16000 / sample_rate)
                audio = signal.resample(audio, num_samples)
            
            # Normalize
            audio = audio / np.abs(audio).max() if np.abs(audio).max() > 0 else audio
            
            # Detect language using Whisper's built-in detection
            audio_tensor = torch.from_numpy(audio).to(self.device)
            if self.compute_type == "float16" and self.device == "cuda":
                audio_tensor = audio_tensor.half()
            
            # Whisper's detect_language method
            audio_features = whisper.log_mel_spectrogram(audio_tensor)
            _, probs = self.model.detect_language(audio_features)
            
            # Get top language
            lang_code = max(probs, key=probs.get)
            confidence = probs[lang_code]
            
            logger.debug(f"Detected language: {lang_code} (confidence: {confidence:.2f})")
            
            return lang_code, confidence
            
        except Exception as e:
            logger.error(f"❌ Language detection error: {e}")
            return "unknown", 0.0
    
    def unload(self):
        """Unload model from memory"""
        if self.model is not None:
            del self.model
            self.model = None
            self.loaded = False
            
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            logger.info("Whisper model unloaded")
    
    def __del__(self):
        """Cleanup on deletion"""
        self.unload()
