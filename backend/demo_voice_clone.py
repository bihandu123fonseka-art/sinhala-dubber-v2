"""
Demo: Sinhala TTS with voice adaptation.

Downloads facebook/mms-tts-sin on first run (~150MB), synthesizes Sinhala
speech, then matches pitch/tempo/energy to a synthetic "speaker".

Outputs WAVs to backend/demo/:
  - tts_plain.wav       plain MMS synthesis (no matching)
  - tts_matched.wav     prosody matched to the simulated speaker
  - speaker_ref.wav     the simulated original speaker reference
"""

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "shared"))

from models.voice_cloner import VoiceCloner  # noqa: E402

OUT_DIR = os.path.join(os.path.dirname(__file__), "demo")
os.makedirs(OUT_DIR, exist_ok=True)

TEXT = "ආයුබෝවන්! අද කාලගුණය ඉතා හොඳයි."  # "Hello! Today's weather is very good."


def make_harmonic_voice(f0_hz: float, sr: int = 16000, duration: float = 2.0) -> np.ndarray:
    """Synthetic speaker: harmonic-rich signal so pitch tracking works."""
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    y = np.zeros_like(t)
    for k, amp in zip(range(1, 6), [1.0, 0.5, 0.33, 0.25, 0.2]):
        y += amp * np.sin(2 * np.pi * k * f0_hz * t)
    return (y / np.max(np.abs(y)) * 0.15).astype(np.float32)


def main():
    print("Loading VoiceCloner (downloads MMS Sinhala model on first run)...")
    cloner = VoiceCloner(device="cpu", enable_voice_cloning=True)
    ok = cloner.load()
    print(f"load() = {ok}, model_type = {cloner.model_type}, sample_rate = {cloner.sample_rate}")

    if cloner.model_type != "mms":
        print("MMS model failed to load - using placeholder. Check pip/network.")
        return 1

    # 1. Plain synthesis (no matching)
    t0 = time.time()
    plain = cloner.synthesize(TEXT)
    print(f"plain synthesis: {plain['duration']:.2f}s in {plain['processing_time']:.2f}s")

    # 2. Simulated original speaker (female, ~210 Hz)
    speaker = make_harmonic_voice(f0_hz=210.0)
    import soundfile as sf
    sf.write(os.path.join(OUT_DIR, "speaker_ref.wav"), speaker, 16000)

    features = cloner.extract_voice_features(speaker, 16000)
    print("speaker features:", {k: round(v, 1) if isinstance(v, float) else v for k, v in features.items()})

    # 3. Voice-matched synthesis
    t0 = time.time()
    matched = cloner.synthesize(TEXT, voice_features=features)
    print(f"matched synthesis: {matched['duration']:.2f}s in {matched['processing_time']:.2f}s, "
          f"voice_similarity={matched['voice_similarity']:.2f}")

    sf.write(os.path.join(OUT_DIR, "tts_plain.wav"), plain["audio"], plain["sample_rate"])
    sf.write(os.path.join(OUT_DIR, "tts_matched.wav"), matched["audio"], matched["sample_rate"])

    # 4. Verify pitch actually shifted
    p_plain = cloner._estimate_pitch(plain["audio"], plain["sample_rate"])
    p_matched = cloner._estimate_pitch(matched["audio"], matched["sample_rate"])
    print(f"pitch: plain={p_plain:.1f}Hz -> matched={p_matched:.1f}Hz (target ~{features['pitch_mean']:.1f}Hz)")

    print(f"\nWAVs written to {os.path.abspath(OUT_DIR)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())