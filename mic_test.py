"""
Mic test: measures your room's noise and your voice, shows what Google hears,
and tells you which settings to put in src/config.py.

Close Little first (say "quit Little"), then run:
    venv\\Scripts\\python mic_test.py
"""
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import config
from voice import Ears, Mic, UNCLEAR, rms


def measure(mic, seconds):
    levels = []
    end = time.time() + seconds
    while time.time() < end:
        levels.append(rms(mic.read()))
    return levels


def bar(level, scale):
    n = int(min(level / scale, 1.0) * 40)
    return "#" * n + "." * (40 - n)


def main():
    import speech_recognition as sr
    mic = Mic()
    mic.open()
    mic.flush()

    print("\n1) Stay QUIET for 3 seconds (normal room noise: fan etc. is fine)...")
    time.sleep(0.5)
    noise = measure(mic, 3)
    noise_med = statistics.median(noise)
    noise_hi = sorted(noise)[int(len(noise) * 0.9)]

    print("2) Now say a normal command at normal volume, e.g. 'open Chrome'. Go!")
    frames = []
    speech = []
    end = time.time() + 4
    while time.time() < end:
        f = mic.read()
        frames.append(f)
        speech.append(rms(f))
    speech_hi = sorted(speech)[int(len(speech) * 0.9)]
    mic.close()

    scale = max(speech_hi, noise_hi, 1) * 1.1
    print("\n               level")
    print(f"room noise     {noise_med:6.0f}  {bar(noise_med, scale)}")
    print(f"noise peaks    {noise_hi:6.0f}  {bar(noise_hi, scale)}")
    print(f"your voice     {speech_hi:6.0f}  {bar(speech_hi, scale)}")

    print("\nWhat Google heard:", end=" ")
    text = Ears().recognize(sr.AudioData(b"".join(frames), Mic.RATE, 2))
    print(repr(text) if text is not UNCLEAR else "(couldn't understand)")

    ratio = speech_hi / max(noise_med, 1)
    current_thr = max(config.MIN_SPEECH_ENERGY, noise_med * config.SPEECH_OVER_NOISE) / config.MIC_SENSITIVITY
    print(f"\nYour voice is {ratio:.1f}x louder than the room. Little currently needs {current_thr:.0f} to hear you.")

    print("\nSuggested settings for src/config.py:")
    if speech_hi < noise_hi * 1.3:
        print("  Your voice is barely above the noise. Speak closer to the mic, use earphones with a mic,")
        print("  or move away from the fan/noise. Software can't separate them well at this level.")
    # put the trigger point between the noise peaks and your voice
    target = (noise_hi * 1.4 + speech_hi * 0.6) / 2
    target = max(target, noise_hi * 1.25)
    over = max(1.5, min(target / max(noise_med, 1), 6.0))
    min_energy = int(max(80, min(noise_hi * 1.2, speech_hi * 0.5)))
    print(f"  SPEECH_OVER_NOISE = {over:.1f}")
    print(f"  MIN_SPEECH_ENERGY = {min_energy}")
    print("  MIC_SENSITIVITY = 1.0")
    if ratio < 4:
        print("  END_OF_SPEECH_RATIO = 0.9      # noisy room: end sentences sooner")
        print("  PAUSE_SECONDS = 0.8")
    if text is UNCLEAR and speech_hi > noise_hi * 1.3:
        print('  SPEECH_LANGUAGE = "en-US"      # try this if Google keeps not understanding you')
    print("\nPaste this whole output to Claude if you're not sure what to change.\n")


if __name__ == "__main__":
    main()
