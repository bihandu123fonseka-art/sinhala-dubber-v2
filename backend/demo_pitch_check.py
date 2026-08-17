"""Quick pitch-matching check across male/female/neutral targets."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "shared"))

from models.voice_cloner import VoiceCloner  # noqa: E402


def voice(f0, dur=2.0, sr=16000):
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    y = sum((1 / k) * np.sin(2 * np.pi * k * f0 * t) for k in range(1, 6))
    return (y / np.max(np.abs(y)) * 0.15).astype(np.float32)


def main():
    cloner = VoiceCloner(device="cpu", enable_voice_cloning=True)
    cloner.load()
    if cloner.model_type != "mms":
        print("MMS not loaded - aborting")
        return 1

    SENTENCE = "ආයුබෝවන්! අද කාලගුණය ඉතා හොඳයි. අපි සතුටින් සිටිමු."

    for f0 in (120.0, 210.0, 165.0):
        ref = voice(f0)
        feats = cloner.extract_voice_features(ref, 16000)
        plain = cloner.synthesize(SENTENCE)
        matched = cloner.synthesize(SENTENCE, voice_features=feats)
        p0 = cloner._estimate_pitch(plain["audio"], plain["sample_rate"])
        p1 = cloner._estimate_pitch(matched["audio"], matched["sample_rate"])
        print(
            "target={:.0f}Hz detected={:.0f}Hz | plain={:.0f}Hz matched={:.0f}Hz | "
            "sim={:.2f} | {}".format(
                f0, feats["pitch_mean"], p0 or 0, p1 or 0,
                matched["voice_similarity"], feats["gender"]
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())