"""
Audio Separator using Demucs
Separates vocals from background music
"""

import logging
import time
from typing import Dict, Tuple

import numpy as np
import torch

logger = logging.getLogger(__name__)


class AudioSeparator:
    """
    Demucs-based audio separator for vocal/music separation
    """
    
    def __init__(
        self,
        model_name: str = "htdemucs",
        device: str = "cuda",
        shifts: int = 1,
        overlap: float = 0.25
    ):
        """
        Initialize audio separator
        
        Args:
            model_name: Demucs model name (htdemucs, htdemucs_ft, mdx_extra)
            device: Device to use (cuda or cpu)
            shifts: Number of random shifts for better separation
            overlap: Overlap between chunks
        """
        self.model_name = model_name
        self.device = device
        self.shifts = shifts
        self.overlap = overlap
        
        self.model = None
        self.loaded = False
        
        logger.info(f"Initializing audio separator: {model_name}")
    
    def load(self) -> bool:
        """
        Load the Demucs model
        
        Returns:
            True if successful, False otherwise
        """
        try:
            start_time = time.time()
            logger.info(f"Loading Demucs model '{self.model_name}' on {self.device}...")
            
            # Check device
            if self.device == "cuda" and not torch.cuda.is_available():
                logger.warning("CUDA not available, falling back to CPU")
                self.device = "cpu"
            
            # Import demucs (lazy import)
            try:
                from demucs.pretrained import get_model
                from demucs.apply import apply_model
            except ImportError:
                logger.error("Demucs not installed. Install with: pip install demucs")
                return False
            
            # Load model
            self.model = get_model(self.model_name)
            self.model.to(self.device)
            self.model.eval()
            
            # Store apply_model function
            self.apply_model = apply_model
            
            self.loaded = True
            load_time = time.time() - start_time
            
            logger.info(f"✅ Demucs model loaded in {load_time:.2f}s")
            
            if self.device == "cuda":
                memory_used = torch.cuda.memory_allocated() / 1e9
                logger.info(f"GPU memory used: {memory_used:.2f}GB")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to load Demucs model: {e}")
            self.loaded = False
            return False
    
    def separate(
        self,
        audio: np.ndarray,
        sample_rate: int = 44100
    ) -> Dict[str, np.ndarray]:
        """
        Separate audio into vocals and accompaniment
        
        Args:
            audio: Input audio as numpy array (float32, mono or stereo)
            sample_rate: Sample rate of audio
        
        Returns:
            Dictionary with:
            - vocals: Isolated vocal track
            - accompaniment: Background music and other sounds
            - other_stems: Dictionary of other separated stems (bass, drums, etc.)
        """
        if not self.loaded or self.model is None:
            raise RuntimeError("Model not loaded. Call load() first.")
        
        start_time = time.time()
        
        try:
            # Ensure audio is 2D (stereo) for Demucs
            if audio.ndim == 1:
                # Convert mono to stereo
                audio = np.stack([audio, audio], axis=0)
            elif audio.ndim == 2 and audio.shape[0] != 2:
                # If channels are in wrong dimension
                if audio.shape[1] == 2:
                    audio = audio.T
                else:
                    # Convert single channel to stereo
                    audio = np.stack([audio[0], audio[0]], axis=0)
            
            # Convert to torch tensor
            wav = torch.from_numpy(audio).to(self.device)
            
            # Ensure float32
            if wav.dtype != torch.float32:
                wav = wav.float()
            
            # Add batch dimension
            wav = wav.unsqueeze(0)
            
            # Apply model
            with torch.no_grad():
                sources = self.apply_model(
                    self.model,
                    wav,
                    shifts=self.shifts,
                    overlap=self.overlap,
                    split=True  # Split for lower memory usage
                )
            
            # sources shape: (batch=1, stems=4, channels=2, samples)
            # Demucs typically separates into: drums, bass, other, vocals
            
            # Extract sources
            sources = sources[0]  # Remove batch dimension
            
            # Get vocal and accompaniment
            # Demucs order: [drums, bass, other, vocals]
            if sources.shape[0] >= 4:
                vocals = sources[3].cpu().numpy()  # Vocals
                # Sum other sources for accompaniment
                accompaniment = sources[:3].sum(dim=0).cpu().numpy()
            else:
                # Fallback if model structure is different
                vocals = sources[-1].cpu().numpy()
                accompaniment = sources[:-1].sum(dim=0).cpu().numpy()
            
            # Convert stereo to mono for vocals (simpler processing)
            vocals_mono = vocals.mean(axis=0)
            
            # Keep accompaniment stereo
            processing_time = time.time() - start_time
            
            logger.debug(
                f"Separated {len(audio[0])/sample_rate:.2f}s audio in {processing_time:.3f}s"
            )
            
            return {
                "vocals": vocals_mono.astype(np.float32),
                "accompaniment": accompaniment.astype(np.float32),
                "processing_time": processing_time,
                "sample_rate": sample_rate
            }
            
        except Exception as e:
            logger.error(f"❌ Audio separation error: {e}")
            # Return original audio on error
            mono_audio = audio.mean(axis=0) if audio.ndim > 1 else audio
            return {
                "vocals": mono_audio.astype(np.float32),
                "accompaniment": np.zeros_like(audio, dtype=np.float32),
                "error": str(e),
                "processing_time": time.time() - start_time
            }
    
    def separate_simple(
        self,
        audio: np.ndarray,
        sample_rate: int = 44100
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Simple separation returning just vocals and accompaniment
        
        Args:
            audio: Input audio
            sample_rate: Sample rate
        
        Returns:
            Tuple of (vocals, accompaniment)
        """
        result = self.separate(audio, sample_rate)
        return result["vocals"], result["accompaniment"]
    
    def unload(self):
        """Unload model from memory"""
        if self.model is not None:
            del self.model
            self.model = None
        
        self.loaded = False
        
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        logger.info("Demucs model unloaded")
    
    def __del__(self):
        """Cleanup on deletion"""
        self.unload()
