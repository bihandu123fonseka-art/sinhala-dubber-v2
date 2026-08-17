"""
Audio Processor
Integrates all models into a cohesive processing pipeline
"""

import asyncio
import logging
import time
from typing import Dict, Optional

import numpy as np

from models import ModelManager

logger = logging.getLogger(__name__)


class AudioProcessor:
    """
    Processes audio through the complete dubbing pipeline:
    1. Separate vocals from music
    2. Transcribe vocals to text
    3. Translate text to Sinhala
    4. Synthesize Sinhala speech with voice cloning
    5. Mix with original music
    """
    
    def __init__(self, model_manager: ModelManager, config: Dict):
        """
        Initialize audio processor
        
        Args:
            model_manager: Initialized model manager
            config: Configuration dictionary
        """
        self.model_manager = model_manager
        self.config = config
        
        # Get models
        self.whisper = model_manager.get_model("whisper")
        self.nllb = model_manager.get_model("nllb")
        self.demucs = model_manager.get_model("demucs")
        self.tts = model_manager.get_model("tts")
        
        # Configuration
        self.sample_rate = config.get("audio", {}).get("sample_rate", 16000)
        self.enable_separation = config.get("features", {}).get("enable_music_preservation", True)
        self.enable_voice_cloning = config.get("features", {}).get("enable_voice_cloning", True)
        
        # Context for better translation
        self.context_sentences = []
        
        logger.info("AudioProcessor initialized")
    
    async def process_chunk(
        self,
        audio_data: np.ndarray,
        sample_rate: int = 16000,
        chunk_id: Optional[int] = None,
        voice_features: Optional[Dict] = None
    ) -> Dict:
        """
        Process a single audio chunk through the complete pipeline

        Args:
            audio_data: Audio data as numpy array (float32, mono)
            sample_rate: Sample rate of input audio
            chunk_id: Optional chunk identifier for tracking
            voice_features: Pre-computed speaker features to reuse (extracted
                            once per connection for live latency)
        
        Returns:
            Dictionary with:
            - dubbed_audio: Processed audio with Sinhala dubbing
            - vocals_only: Isolated vocals (for debugging)
            - music_only: Background music
            - transcription: Original transcribed text
            - translation: Sinhala translation
            - detected_language: Detected source language
            - processing_times: Timing breakdown
            - metadata: Additional processing info
        """
        start_time = time.time()
        timings = {}
        
        try:
            # Convert sample rate if needed
            if sample_rate != self.sample_rate:
                audio_data = self._resample(audio_data, sample_rate, self.sample_rate)
                sample_rate = self.sample_rate
            
            # Step 1: Vocal Separation (if enabled)
            if self.enable_separation and self.demucs and self.demucs.loaded:
                sep_start = time.time()
                
                # Demucs expects stereo, convert mono to stereo
                if audio_data.ndim == 1:
                    stereo_audio = np.stack([audio_data, audio_data], axis=0)
                else:
                    stereo_audio = audio_data
                
                separation_result = self.demucs.separate(stereo_audio, sample_rate)
                vocals = separation_result["vocals"]
                music = separation_result["accompaniment"]
                
                timings["separation"] = time.time() - sep_start
                logger.debug(f"Separated vocals in {timings['separation']:.3f}s")
            else:
                # No separation, use full audio
                vocals = audio_data if audio_data.ndim == 1 else audio_data.mean(axis=0)
                music = np.zeros_like(vocals)
                timings["separation"] = 0
            
            # Step 2: Speech-to-Text
            stt_start = time.time()
            
            if self.whisper and self.whisper.loaded:
                transcription_result = self.whisper.transcribe(vocals, sample_rate)
                transcription = transcription_result["text"]
                detected_language = transcription_result["language"]
                confidence = transcription_result["confidence"]
                
                timings["stt"] = time.time() - stt_start
                logger.debug(f"Transcribed in {timings['stt']:.3f}s: '{transcription}' ({detected_language})")
            else:
                transcription = "[STT not available]"
                detected_language = "unknown"
                confidence = 0.0
                timings["stt"] = 0
            
            # Step 3: Translation to Sinhala
            trans_start = time.time()
            
            if self.nllb and self.nllb.loaded and transcription:
                translation_result = self.nllb.translate(
                    transcription,
                    source_lang=detected_language,
                    context=self.context_sentences[-2:] if self.context_sentences else None
                )
                translation = translation_result["translated_text"]
                trans_confidence = translation_result["confidence"]
                
                # Update context for next translation
                if transcription:
                    self.context_sentences.append(transcription)
                    if len(self.context_sentences) > 3:
                        self.context_sentences.pop(0)
                
                timings["translation"] = time.time() - trans_start
                logger.debug(f"Translated in {timings['translation']:.3f}s: '{translation}'")
            else:
                translation = "[Translation not available]"
                trans_confidence = 0.0
                timings["translation"] = 0
            
            # Step 4: Extract voice features (if voice cloning enabled)
            # Extraction is expensive (librosa analysis) and the speaker does
            # not change mid-video: the caller caches it after the first
            # window and passes it back on subsequent calls.
            extracted_features = None
            if self.enable_voice_cloning and self.tts and self.tts.loaded:
                feat_start = time.time()
                if voice_features is not None:
                    extracted_features = voice_features
                else:
                    extracted_features = self.tts.extract_voice_features(vocals, sample_rate)
                timings["voice_features"] = time.time() - feat_start
            else:
                timings["voice_features"] = 0
            
            # Step 5: Text-to-Speech (Sinhala)
            tts_start = time.time()
            
            if self.tts and self.tts.loaded and translation:
                synthesis_result = self.tts.synthesize(
                    translation,
                    voice_features=extracted_features
                )
                dubbed_vocals = synthesis_result["audio"]
                voice_similarity = synthesis_result.get("voice_similarity", 0.0)
                tts_sample_rate = synthesis_result["sample_rate"]
                
                # Resample TTS output to match expected sample rate
                if tts_sample_rate != sample_rate:
                    dubbed_vocals = self._resample(dubbed_vocals, tts_sample_rate, sample_rate)
                
                timings["tts"] = time.time() - tts_start
                logger.debug(f"Synthesized in {timings['tts']:.3f}s")
            else:
                # Return silence if TTS not available
                dubbed_vocals = np.zeros(len(vocals), dtype=np.float32)
                voice_similarity = 0.0
                timings["tts"] = 0
            
            # Step 6: Audio Mixing
            mix_start = time.time()
            
            # Match lengths
            target_length = max(len(dubbed_vocals), len(music) if music.ndim == 1 else len(music[0]))
            
            # Pad shorter audio
            if len(dubbed_vocals) < target_length:
                dubbed_vocals = np.pad(dubbed_vocals, (0, target_length - len(dubbed_vocals)))
            elif len(dubbed_vocals) > target_length:
                dubbed_vocals = dubbed_vocals[:target_length]
            
            # Mix dubbed vocals with original music
            if music.ndim > 1:
                # Convert stereo music to mono for simplicity
                music_mono = music.mean(axis=0) if music.shape[0] == 2 else music[0]
            else:
                music_mono = music
            
            if len(music_mono) < target_length:
                music_mono = np.pad(music_mono, (0, target_length - len(music_mono)))
            elif len(music_mono) > target_length:
                music_mono = music_mono[:target_length]
            
            # Mix with appropriate levels
            vocal_gain = 0.8
            music_gain = 0.6
            
            dubbed_audio = (dubbed_vocals * vocal_gain + music_mono * music_gain).astype(np.float32)
            
            # Normalize to prevent clipping
            max_val = np.abs(dubbed_audio).max()
            if max_val > 1.0:
                dubbed_audio = dubbed_audio / max_val
            
            timings["mixing"] = time.time() - mix_start
            
            # Total time
            total_time = time.time() - start_time
            timings["total"] = total_time
            
            logger.info(
                f"Chunk {chunk_id if chunk_id else '?'} processed in {total_time:.3f}s "
                f"(sep:{timings['separation']:.3f}s, stt:{timings['stt']:.3f}s, "
                f"trans:{timings['translation']:.3f}s, tts:{timings['tts']:.3f}s)"
            )
            
            return {
                "dubbed_audio": dubbed_audio,
                "vocals_only": vocals,
                "music_only": music_mono,
                "transcription": transcription,
                "translation": translation,
                "detected_language": detected_language,
                "confidence": confidence,
                "translation_confidence": trans_confidence,
                "voice_similarity": voice_similarity,
                "voice_features": extracted_features,
                "processing_times": timings,
                "sample_rate": sample_rate,
                "chunk_id": chunk_id,
                "success": True
            }
            
        except Exception as e:
            logger.error(f"Error processing chunk {chunk_id}: {e}", exc_info=True)
            
            # Return error result with original audio
            return {
                "dubbed_audio": audio_data,
                "vocals_only": audio_data,
                "music_only": np.zeros_like(audio_data),
                "transcription": "",
                "translation": "",
                "detected_language": "unknown",
                "confidence": 0.0,
                "translation_confidence": 0.0,
                "voice_similarity": 0.0,
                "processing_times": timings,
                "sample_rate": sample_rate,
                "chunk_id": chunk_id,
                "success": False,
                "error": str(e)
            }
    
    def _resample(self, audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
        """
        Resample audio to different sample rate
        
        Args:
            audio: Input audio
            orig_sr: Original sample rate
            target_sr: Target sample rate
        
        Returns:
            Resampled audio
        """
        if orig_sr == target_sr:
            return audio
        
        try:
            from scipy import signal
            num_samples = int(len(audio) * target_sr / orig_sr)
            resampled = signal.resample(audio, num_samples)
            return resampled.astype(np.float32)
        except Exception as e:
            logger.warning(f"Resampling failed: {e}, returning original")
            return audio
    
    def clear_context(self):
        """Clear translation context"""
        self.context_sentences.clear()
        logger.debug("Context cleared")
    
    def get_statistics(self) -> Dict:
        """Get processing statistics"""
        return {
            "models_loaded": self.model_manager.loaded,
            "context_sentences": len(self.context_sentences),
            "sample_rate": self.sample_rate,
            "features": {
                "separation_enabled": self.enable_separation,
                "voice_cloning_enabled": self.enable_voice_cloning
            }
        }
