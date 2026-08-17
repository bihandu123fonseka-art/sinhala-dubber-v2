"""
Model Manager
Coordinates loading and lifecycle of all AI models
"""

import logging
import time
from typing import Dict, Optional

import torch

from .whisper_model import WhisperSTT
from .nllb_translator import NLLBTranslator
from .voice_cloner import VoiceCloner
from .audio_separator import AudioSeparator

logger = logging.getLogger(__name__)


class ModelManager:
    """
    Manages all AI models for the dubbing pipeline
    """
    
    def __init__(self, config: Dict):
        """
        Initialize model manager
        
        Args:
            config: Configuration dictionary with model settings
        """
        self.config = config
        self.models = {}
        self.loaded = False
        
        logger.info("Initializing Model Manager")
    
    def load_all(self) -> bool:
        """
        Load all enabled models into memory.
        Each model is loaded independently: a failure in one model logs an
        error and the loader continues with the rest (best-effort), so a
        partially-available stack (e.g. limited memory Spaces) still works.

        Returns:
            True if at least one model loaded successfully
        """
        try:
            start_time = time.time()
            logger.info("=" * 60)
            logger.info("Loading AI models...")
            logger.info("=" * 60)
            
            # Check GPU availability
            if torch.cuda.is_available():
                gpu_name = torch.cuda.get_device_name(0)
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1e9
                logger.info(f"🎮 GPU: {gpu_name} ({gpu_memory:.1f}GB)")
            else:
                logger.warning("⚠️  No GPU detected, using CPU (slower)")
            
            models_config = self.config.get("models", {})
            
            builders = {
                "whisper": lambda c: WhisperSTT(
                    model_name=c.get("model_name", "large-v3"),
                    device=c.get("device", "cuda"),
                    compute_type=c.get("compute_type", "float16"),
                    engine=c.get("engine", "faster")
                ),
                "nllb": lambda c: NLLBTranslator(
                    model_name=c.get("model_name", "facebook/nllb-200-3.3B"),
                    device=c.get("device", "cuda"),
                    max_length=c.get("max_length", 200),
                    num_beams=c.get("num_beams", 5),
                    engine=c.get("engine", "onnx")
                ),
                "demucs": lambda c: AudioSeparator(
                    model_name=c.get("model_name", "htdemucs"),
                    device=c.get("device", "cuda"),
                    shifts=c.get("shifts", 1),
                    overlap=c.get("overlap", 0.25)
                ),
                "tts": lambda c: VoiceCloner(
                    model_name=c.get("model_name", "sinhala_tts_v1"),
                    device=c.get("device", "cuda"),
                    sample_rate=c.get("sample_rate", 24000),
                    enable_voice_cloning=c.get("voice_cloning_enabled", True)
                )
            }
            
            total = len(builders)
            for index, (name, builder) in enumerate(builders.items(), start=1):
                section = models_config.get(name, {})
                if section.get("enabled", True) is False:
                    logger.info(f"[{index}/{total}] ⏭️ Skipping {name} (disabled in config)")
                    continue
                
                logger.info(f"[{index}/{total}] Loading {name}...")
                try:
                    model = builder(section)
                    if model.load():
                        self.models[name] = model
                    else:
                        logger.error(f"Failed to load {name} - continuing without it")
                except Exception as e:
                    logger.error(f"Error loading {name}: {e} - continuing without it")
            
            # At least one model loaded
            self.loaded = len(self.models) > 0
            total_time = time.time() - start_time
            
            if self.loaded:
                logger.info("\n" + "=" * 60)
                logger.info(
                    f"✅ Loaded {len(self.models)}/{total} model(s) "
                    f"in {total_time:.2f}s: {', '.join(self.models.keys())}"
                )
                logger.info("=" * 60)
            else:
                logger.error(
                    f"❌ No models could be loaded after {total_time:.2f}s"
                )
            
            # Log GPU memory usage
            if torch.cuda.is_available():
                memory_used = torch.cuda.memory_allocated() / 1e9
                memory_total = torch.cuda.get_device_properties(0).total_memory / 1e9
                memory_percent = (memory_used / memory_total) * 100
                logger.info(
                    f"💾 GPU Memory: {memory_used:.2f}GB / {memory_total:.1f}GB "
                    f"({memory_percent:.1f}%)"
                )
            
            return self.loaded
            
        except Exception as e:
            logger.error(f"❌ Failed to load models: {e}")
            self.loaded = False
            return False
    
    def get_model(self, name: str):
        """
        Get a specific model
        
        Args:
            name: Model name (whisper, nllb, demucs, tts)
        
        Returns:
            Model instance or None
        """
        return self.models.get(name)
    
    def unload_all(self):
        """Unload all models from memory"""
        logger.info("Unloading all models...")
        
        for name, model in self.models.items():
            try:
                if model and hasattr(model, 'unload'):
                    model.unload()
                    logger.info(f"✅ Unloaded {name}")
            except Exception as e:
                logger.error(f"❌ Error unloading {name}: {e}")
        
        self.models.clear()
        self.loaded = False
        
        # Clear GPU cache
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        logger.info("All models unloaded")
    
    def get_status(self) -> Dict:
        """
        Get status of all models
        
        Returns:
            Dictionary with model status information
        """
        status = {
            "loaded": self.loaded,
            "models": {}
        }
        
        for name, model in self.models.items():
            status["models"][name] = {
                "loaded": model.loaded if hasattr(model, 'loaded') else False,
                "model_name": model.model_name if hasattr(model, 'model_name') else "unknown"
            }
        
        if torch.cuda.is_available():
            status["gpu"] = {
                "available": True,
                "name": torch.cuda.get_device_name(0),
                "memory_used_gb": torch.cuda.memory_allocated() / 1e9,
                "memory_total_gb": torch.cuda.get_device_properties(0).total_memory / 1e9
            }
        else:
            status["gpu"] = {"available": False}
        
        return status
    
    def __del__(self):
        """Cleanup on deletion"""
        self.unload_all()
