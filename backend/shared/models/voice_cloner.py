"""
Voice Cloner and Sinhala TTS
Handles text-to-speech with voice adaptation.

Uses Meta's MMS-TTS Sinhala model (facebook/mms-tts-sin) for real Sinhala
speech synthesis, then applies prosody matching to the extracted voice
features of the original speaker (pitch, tempo, energy) so the dubbed voice
sounds similar in tone.

If the MMS model cannot be loaded (offline / not installed), it falls back
to a placeholder sine tone so the pipeline keeps working.
"""

import logging
import os
import time
from typing import Dict, Optional

import numpy as np
import torch

logger = logging.getLogger(__name__)

# Default Sinhala TTS model (transformers-format VITS, ungated)
DEFAULT_MODEL_NAME = "tharushaudana/mms-tts-sinhala-custom-vocab-v2"

# Fallbacks tried in order if the configured model fails:
#   - Meta's official MMS Sinhala (gated - needs `huggingface-cli login`
#     and accepting the license at https://huggingface.co/facebook/mms-tts-sin)
FALLBACK_MODEL_NAMES = [
    "tharushaudana/mms-tts-sinhala-custom-vocab-v2",
    "tharushaudana/mms-tts-sinhala-custom-vocab",
    "facebook/mms-tts-sin",
]

# MMS output sample rate (VITS config for mms-tts models)
MMS_SAMPLE_RATE = 16000


class VoiceCloner:
    """
    Voice cloning and Sinhala TTS wrapper

    1. Basic Sinhala TTS (MMS-TTS)
    2. Voice characteristic extraction (pitch, tempo, energy)
    3. Voice adaptation - matching the prosody of the original speaker
    """

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
        device: str = "cuda",
        sample_rate: int = 24000,
        enable_voice_cloning: bool = True
    ):
        """
        Initialize voice cloner

        Args:
            model_name: TTS model identifier (HF repo, e.g. facebook/mms-tts-sin)
            device: Device to use (cuda or cpu)
            sample_rate: Output sample rate
            enable_voice_cloning: Enable voice characteristic matching
        """
        self.model_name = model_name
        self.device = device
        self.sample_rate = sample_rate
        self.enable_voice_cloning = enable_voice_cloning

        self.model = None
        self.tokenizer = None
        self.vocoder = None
        self.loaded = False
        self.model_type = "none"  # "mms" | "placeholder"

        logger.info(f"Initializing Voice Cloner: {model_name}")

    def load(self) -> bool:
        """
        Load the Sinhala TTS model

        Returns:
            True if successful (real model or placeholder fallback)
        """
        try:
            start_time = time.time()
            logger.info(f"Loading TTS model '{self.model_name}' on {self.device}...")

            # Check device
            if self.device == "cuda" and not torch.cuda.is_available():
                logger.warning("CUDA not available, falling back to CPU")
                self.device = "cpu"

            # Load real Sinhala TTS (transformers VITS, e.g. MMS Sinhala)
            from transformers import VitsModel, AutoTokenizer

            candidates = [self.model_name] + [
                name for name in FALLBACK_MODEL_NAMES if name != self.model_name
            ]

            last_error = None
            for candidate in candidates:
                try:
                    logger.info(f"Attempting to load TTS model '{candidate}'...")
                    self.model = VitsModel.from_pretrained(
                        candidate,
                        token=os.getenv("HF_TOKEN")
                    )
                    self.tokenizer = AutoTokenizer.from_pretrained(
                        candidate,
                        token=os.getenv("HF_TOKEN")
                    )
                    self.model.eval()
                    self.model = self.model.to(self.device)
                    self.model_name = candidate
                    break
                except Exception as e:
                    last_error = e
                    logger.warning(f"Failed to load '{candidate}': {e}")
                    self.model = None
                    self.tokenizer = None
            else:
                raise last_error or RuntimeError("No TTS model could be loaded")

            # MMS outputs 16kHz mono
            self.sample_rate = MMS_SAMPLE_RATE
            self.model_type = "mms"
            self.loaded = True
            load_time = time.time() - start_time

            logger.info(f"✅ Sinhala TTS loaded in {load_time:.2f}s (16kHz): {self.model_name}")

            return True

        except Exception as e:
            logger.error(f"❌ Failed to load MMS TTS model: {e}")
            logger.warning(
                "⚠️  Falling back to placeholder TTS (sine tone). "
                "If 'facebook/mms-tts-sin' is gated, run `huggingface-cli login` "
                "and accept the model license at huggingface.co/facebook/mms-tts-sin "
                "(or set HF_TOKEN), then retry."
            )

            # Placeholder fallback so the pipeline keeps working
            self.model = {"loaded": True, "type": "placeholder"}
            self.vocoder = {"loaded": True}
            self.model_type = "placeholder"
            self.loaded = True

            return True

    def extract_voice_features(
        self,
        audio: np.ndarray,
        sample_rate: int = 16000
    ) -> Dict:
        """
        Extract voice characteristics from audio for cloning

        Args:
            audio: Audio data as numpy array
            sample_rate: Sample rate of audio

        Returns:
            Dictionary of voice features:
            - pitch_mean: Average pitch in Hz
            - pitch_std: Pitch variation
            - tempo: Speaking rate
            - energy: Voice energy/loudness
            - formants: Vowel characteristics
        """
        try:
            import librosa

            # Extract pitch (F0)
            f0, voiced_flag, _ = librosa.pyin(
                audio,
                fmin=librosa.note_to_hz('C2'),
                fmax=librosa.note_to_hz('C7'),
                sr=sample_rate
            )

            # Remove NaN values
            f0_clean = f0[~np.isnan(f0)]

            if len(f0_clean) == 0:
                logger.warning("No pitch detected in audio")
                return self._default_voice_features()

            # Calculate pitch statistics
            pitch_mean = np.mean(f0_clean)
            pitch_std = np.std(f0_clean)

            # Estimate tempo
            onset_env = librosa.onset.onset_strength(y=audio, sr=sample_rate)
            tempo = librosa.feature.tempo(onset_envelope=onset_env, sr=sample_rate)[0]

            # Calculate energy
            rms = librosa.feature.rms(y=audio)[0]
            energy = np.mean(rms)

            # Extract spectral features for voice timbre
            spectral_centroids = librosa.feature.spectral_centroid(y=audio, sr=sample_rate)[0]
            spectral_centroid = np.mean(spectral_centroids)

            logger.debug(
                f"Voice features: pitch={pitch_mean:.1f}Hz, "
                f"tempo={tempo:.1f}bpm, energy={energy:.3f}"
            )

            return {
                "pitch_mean": float(pitch_mean),
                "pitch_std": float(pitch_std),
                "tempo": float(tempo),
                "energy": float(energy),
                "spectral_centroid": float(spectral_centroid),
                "gender": self._estimate_gender(pitch_mean)
            }

        except Exception as e:
            logger.error(f"❌ Voice feature extraction error: {e}")
            return self._default_voice_features()

    @staticmethod
    def _transliterate_to_iast(text: str) -> str:
        """
        Best-effort Sinhala script -> IAST Latin transliteration.

        The transformers Sinhala TTS models (MMS fine-tunes) are trained on
        IAST-style Latin text (a, ā, ē, ṭ, ḷ, ...), not native Sinhala script,
        so input text must be transliterated before synthesis.
        """
        # Single-codepoint maps
        map_dict = {
            # Independent vowels
            "අ": "a", "ආ": "ā", "ඇ": "æ", "ඈ": "ǣ", "ඉ": "i", "ඊ": "ī",
            "උ": "u", "ඌ": "ū", "ඍ": "ṛ", "ඎ": "ṝ", "ඏ": "ḷ", "ඐ": "ḹ",
            "එ": "e", "ඒ": "ē", "ඔ": "o", "ඕ": "ō", "ඖ": "au",
            # Consonants
            "ක": "k", "ඛ": "kh", "ග": "g", "ඝ": "gh", "ඞ": "ṅ", "ඟ": "ng",
            "ච": "c", "ඡ": "ch", "ජ": "j", "ඣ": "jh", "ඤ": "ñ", "ඥ": "gn", "ඦ": "jñ",
            "ට": "ṭ", "ඨ": "ṭh", "ඩ": "ḍ", "ඪ": "ḍh", "ණ": "ṇ", "ඬ": "nḍ",
            "ත": "t", "ථ": "th", "ද": "d", "ධ": "dh", "න": "n", "ඳ": "nḍ",
            "ප": "p", "ඵ": "ph", "බ": "b", "භ": "bh", "ම": "m", "ඹ": "mb",
            "ය": "y", "ර": "r", "ල": "l", "ව": "v",
            "ශ": "ś", "ෂ": "ṣ", "ස": "s", "හ": "h", "ළ": "ḷ", "ෆ": "f",
            # Vowel signs
            "ා": "ā", "ැ": "æ", "ෑ": "ǣ", "ි": "i", "ී": "ī",
            "ු": "u", "ූ": "ū", "ෘ": "ṛ", "ෙ": "e", "ේ": "ē",
            "ො": "o", "ෝ": "ō", "ෞ": "au",
            # Modifiers
            "්": "", "ං": "ṃ", "ඃ": "ḥ",
            # Sinhala numerals
            "෦": "0", "෧": "1", "෨": "2", "෩": "3", "෪": "4",
            "෫": "5", "෬": "6", "෭": "7", "෮": "8", "෯": "9",
            # Punctuation
            "෴": "", "।": "",
        }
        # str.translate only honors integer (ordinal) keys
        out = text.translate({ord(k): v for k, v in map_dict.items()})
        # Drop any remaining unmapped Sinhala characters
        out = "".join(
            ch for ch in out if not ("\u0d80" <= ch <= "\u0dff")
        )
        return out.lower().strip()

    def _default_voice_features(self) -> Dict:
        """Return default voice features"""
        return {
            "pitch_mean": 150.0,  # Neutral pitch
            "pitch_std": 20.0,
            "tempo": 120.0,
            "energy": 0.1,
            "spectral_centroid": 1000.0,
            "gender": "neutral"
        }

    def _estimate_gender(self, pitch_mean: float) -> str:
        """Estimate gender from pitch (rough heuristic)"""
        if pitch_mean < 165:
            return "male"
        elif pitch_mean > 185:
            return "female"
        else:
            return "neutral"

    def _estimate_pitch(self, audio: np.ndarray, sample_rate: int) -> Optional[float]:
        """Estimate median pitch of an audio clip (Hz), or None if unvoiced."""
        try:
            import librosa

            audio = np.asarray(audio, dtype=np.float32)
            duration = len(audio) / sample_rate
            if duration < 0.04:
                return None

            # Adaptive analysis window: short clips need a shorter frame
            frame_length, hop_length = 2048, 512
            if duration < 0.8:
                frame_length, hop_length = 1024, 256
            if len(audio) < frame_length:
                frame_length = max(512, len(audio))
            if len(audio) < frame_length:
                audio = np.pad(audio, (0, frame_length - len(audio)))

            f0, _, _ = librosa.pyin(
                audio,
                fmin=librosa.note_to_hz('C2'),
                fmax=librosa.note_to_hz('C7'),
                sr=sample_rate,
                frame_length=frame_length,
                hop_length=hop_length
            )
            f0_clean = f0[~np.isnan(f0)]
            if len(f0_clean) == 0:
                # Fallback: yin is more permissive on very short clips
                yin_f0 = librosa.yin(
                    audio,
                    fmin=librosa.note_to_hz('C2'),
                    fmax=librosa.note_to_hz('C7'),
                    sr=sample_rate,
                    frame_length=frame_length,
                    hop_length=hop_length
                )
                yin_f0 = yin_f0[yin_f0 > 0]
                if len(yin_f0) == 0:
                    return None
                return float(np.median(yin_f0))
            return float(np.median(f0_clean))
        except Exception:
            return None

    def _apply_prosody_matching(
        self,
        audio: np.ndarray,
        sample_rate: int,
        voice_features: Dict
    ) -> np.ndarray:
        """
        Shift pitch / tempo / energy of synthesized speech toward the
        original speaker's voice features.

        This is a lightweight proxy for voice cloning: it matches the
        prosody (F0, speaking rate, loudness) of the target voice. True
        timbre cloning would require a speaker-conditional model (e.g.
        XTTS/OpenVoice trained with Sinhala).
        """
        try:
            import librosa

            current_pitch = self._estimate_pitch(audio, sample_rate)

            # 1. Pitch shift to match target pitch
            target_pitch = float(voice_features.get("pitch_mean", 150.0))
            if current_pitch and current_pitch > 0 and target_pitch > 0:
                # Clamp the shift to +/-1 octave to avoid artifacts
                ratio = min(max(target_pitch / current_pitch, 0.5), 2.0)
                n_steps = 12.0 * np.log2(ratio)
                if abs(n_steps) > 0.05:
                    audio = librosa.effects.pitch_shift(
                        audio, sr=sample_rate, n_steps=n_steps
                    )

            # 2. Time-stretch to match speaking tempo
            target_tempo = float(voice_features.get("tempo", 120.0))
            if 60 <= target_tempo <= 200:
                current_tempo = librosa.feature.tempo(
                    onset_envelope=librosa.onset.onset_strength(y=audio, sr=sample_rate),
                    sr=sample_rate
                )[0]
                if current_tempo > 0:
                    rate = current_tempo / target_tempo
                    rate = min(max(rate, 0.5), 2.0)
                    if abs(rate - 1.0) > 0.05:
                        audio = librosa.effects.time_stretch(audio, rate=rate)

            # 3. Match energy (loudness)
            target_energy = float(voice_features.get("energy", 0.1))
            target_energy = min(max(target_energy, 0.001), 0.9)
            rms = np.sqrt(np.mean(audio ** 2))
            if rms > 0:
                audio = audio * (target_energy / rms)

            return np.asarray(audio, dtype=np.float32)

        except Exception as e:
            logger.error(f"❌ Prosody matching error: {e}")
            return np.asarray(audio, dtype=np.float32)

    def _compute_voice_similarity(
        self,
        generated_audio: np.ndarray,
        sample_rate: int,
        voice_features: Dict
    ) -> float:
        """
        Estimate similarity (0..1) between generated speech and the target
        voice based on how close pitch and energy ended up.
        """
        try:
            current_pitch = self._estimate_pitch(generated_audio, sample_rate)
            target_pitch = float(voice_features.get("pitch_mean", 150.0))

            score = 0.0
            if current_pitch and target_pitch > 0:
                pitch_ratio = current_pitch / target_pitch
                pitch_match = np.exp(-abs(np.log(pitch_ratio)))  # 1.0 = exact
                score += 0.7 * min(pitch_match, 1.0)

            target_energy = float(voice_features.get("energy", 0.1))
            rms = np.sqrt(np.mean(generated_audio ** 2))
            if rms > 0 and target_energy > 0:
                energy_ratio = min(rms / target_energy, target_energy / rms)
                score += 0.3 * min(energy_ratio, 1.0)

            return float(min(max(score, 0.0), 1.0))

        except Exception:
            return 0.0

    def synthesize(
        self,
        text: str,
        voice_features: Optional[Dict] = None,
        language: str = "si"
    ) -> Dict:
        """
        Synthesize Sinhala speech from text

        Args:
            text: Text to synthesize (in Sinhala)
            voice_features: Voice characteristics to match (from extract_voice_features)
            language: Language code (default: 'si' for Sinhala)

        Returns:
            Dictionary with:
            - audio: Generated audio as numpy array
            - sample_rate: Sample rate of audio
            - duration: Duration in seconds
            - voice_similarity: Similarity to target voice (if features provided)
        """
        if not self.loaded:
            raise RuntimeError("Model not loaded. Call load() first.")

        if not text or not text.strip():
            return {
                "audio": np.zeros(int(0.5 * self.sample_rate), dtype=np.float32),
                "sample_rate": self.sample_rate,
                "duration": 0.5,
                "voice_similarity": 0.0
            }

        start_time = time.time()

        try:
            # Step 1: Generate Sinhala speech
            if self.model_type == "mms" and self.tokenizer is not None:
                # The transformers Sinhala TTS models expect IAST-style
                # Latin transliteration, not native Sinhala script.
                model_text = self._transliterate_to_iast(text)
                if not model_text:
                    logger.warning(f"Text transliterated to nothing: {text!r}")
                    return {
                        "audio": np.zeros(int(0.5 * self.sample_rate), dtype=np.float32),
                        "sample_rate": self.sample_rate,
                        "duration": 0.5,
                        "voice_similarity": 0.0,
                        "error": "empty text after transliteration"
                    }
                inputs = self.tokenizer(model_text, return_tensors="pt")
                # VITS's relative position bias breaks on very short
                # sequences ("narrow(): length must be non-negative"), so
                # pad inputs to a safe minimum length.
                if inputs["input_ids"].shape[-1] < 12:
                    inputs = self.tokenizer(
                        text,
                        return_tensors="pt",
                        padding="max_length",
                        max_length=12,
                        truncation=True
                    )
                with torch.no_grad():
                    output = self.model(
                        **inputs.to(self.device)
                    ).waveform
                audio = output.squeeze().cpu().numpy().astype(np.float32)
                model_sample_rate = MMS_SAMPLE_RATE
            else:
                # Placeholder fallback: sine tone
                word_count = len(text.split())
                duration = max(0.5, word_count / 2.5)
                t = np.linspace(0, duration, int(self.sample_rate * duration))
                frequency = 200
                amplitude = 0.1
                if voice_features and self.enable_voice_cloning:
                    frequency = voice_features.get("pitch_mean", 200)
                    amplitude = voice_features.get("energy", 0.1)
                audio = (amplitude * np.sin(2 * np.pi * frequency * t)).astype(np.float32)
                model_sample_rate = self.sample_rate

            # Step 2: Match prosody to the original speaker
            if (
                voice_features
                and self.enable_voice_cloning
                and self.model_type == "mms"
            ):
                audio = self._apply_prosody_matching(
                    audio, model_sample_rate, voice_features
                )

            # Step 3: Resample to configured output rate
            if model_sample_rate != self.sample_rate:
                try:
                    import librosa
                    audio = librosa.resample(
                        audio, orig_sr=model_sample_rate, target_sr=self.sample_rate
                    )
                except Exception as e:
                    logger.error(f"❌ Resample error: {e}")

            audio = np.asarray(audio, dtype=np.float32)

            # Step 4: Similarity score (honest estimate)
            voice_similarity = 0.0
            if voice_features and self.enable_voice_cloning:
                voice_similarity = self._compute_voice_similarity(
                    audio, self.sample_rate, voice_features
                )

            processing_time = time.time() - start_time

            logger.debug(
                f"Synthesized {len(text)} chars of Sinhala text "
                f"to {len(audio) / self.sample_rate:.2f}s audio "
                f"in {processing_time:.3f}s (voice_similarity={voice_similarity:.2f})"
            )

            return {
                "audio": audio,
                "sample_rate": self.sample_rate,
                "duration": len(audio) / self.sample_rate,
                "voice_similarity": voice_similarity,
                "processing_time": processing_time,
                "model_type": self.model_type
            }

        except Exception as e:
            logger.error(f"❌ TTS synthesis error: {e}")
            # Return silence on error
            return {
                "audio": np.zeros(int(0.5 * self.sample_rate), dtype=np.float32),
                "sample_rate": self.sample_rate,
                "duration": 0.5,
                "voice_similarity": 0.0,
                "error": str(e)
            }

    def clone_voice(
        self,
        text: str,
        reference_audio: np.ndarray,
        reference_sample_rate: int = 16000
    ) -> Dict:
        """
        Synthesize speech with voice cloning

        Args:
            text: Text to synthesize
            reference_audio: Reference audio for voice cloning
            reference_sample_rate: Sample rate of reference audio

        Returns:
            Synthesized audio with cloned voice
        """
        # Extract features from reference
        voice_features = self.extract_voice_features(
            reference_audio,
            reference_sample_rate
        )

        # Synthesize with features
        return self.synthesize(text, voice_features)

    def unload(self):
        """Unload model from memory"""
        if self.model is not None:
            del self.model
            self.model = None

        if self.tokenizer is not None:
            del self.tokenizer
            self.tokenizer = None

        if self.vocoder is not None:
            del self.vocoder
            self.vocoder = None

        self.loaded = False

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        logger.info("TTS model unloaded")

    def __del__(self):
        """Cleanup on deletion"""
        self.unload()