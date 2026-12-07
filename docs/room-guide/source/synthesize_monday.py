"""Render the guide's narration using Monday's installed offline voice."""
import argparse
import json
from math import gcd
from pathlib import Path
import re
import sys
import wave

import numpy as np
from scipy.signal import resample_poly


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("narration", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    # Both projects are siblings in the Samuel HQ checkout.
    daemon = Path(__file__).resolve().parents[4] / "monday" / "daemon"
    sys.path.insert(0, str(daemon))
    from monday.tts import KokoroTTS

    voice = KokoroTTS()
    default_speed = voice.speed
    args.output.mkdir(exist_ok=True, parents=True)
    scenes = json.loads(args.narration.read_text(encoding="utf-8"))
    missing = []
    for i, (_, _, lines) in enumerate(scenes):
        for j, line in enumerate(lines):
            spoken = line.partition(" || ")[0].replace("‘", "")
            spoken = re.sub(r"’(?!\w)", "", spoken).replace("’", "'")
            # The local fp16 graph can produce non-finite audio on a particular
            # input. Small timing changes let us keep the same speaking voice.
            output = args.output / f"voice-{i}-{j}.wav"
            output.unlink(missing_ok=True)
            for offset in (0.0, -0.02, 0.03):
                voice.speed = default_speed + offset
                try:
                    pcm, sr = voice.synthesize(spoken)
                except (RuntimeError, ValueError):
                    continue
                if not pcm.size or not np.isfinite(pcm).all() or np.max(np.abs(pcm)) < .002:
                    continue
                factor = gcd(sr, 48000)
                pcm = resample_poly(pcm, 48000 // factor, sr // factor)
                with wave.open(str(output), "wb") as wav:
                    wav.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                    wav.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())
                break
            else:
                # The local editor synthesizes any missing take with macOS speech.
                missing.append(output.name)
        print(f"Voice chapter {i + 1}/{len(scenes)}", flush=True)
    print(f"Local voice: {voice.voice}, speed {default_speed}. Fallback takes: {len(missing)}", flush=True)


if __name__ == "__main__":
    main()
